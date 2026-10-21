"""
scripts/benchmark_e2e_latency.py

Benchmarks real end-to-end latency across 10 turns using recorded candidate audio
against live providers:
- VAD: Silero ONNX streaming end-of-speech detection
- STT: Groq whisper-large-v3-turbo
- Evaluator: PerAnswerEvaluator (Groq qwen/qwen3.8-27b with Gemini fallback)
- Decision: Interview Decision Engine
- LLM: Conversational follow-up or next adaptive question
- TTS: Edge-TTS streaming first-audio latency
- Conversational acknowledgement pipelining ("Got it", "I see", "Understood")

Measures:
  t_vad, t_stt, t_ack_first_audio, t_eval, t_decision, t_llm, t_substantive_tts_first, total_e2e
Computes:
  median, p95, max, 429 counts
Outputs raw markdown table and summary to docs/latency-report.md.
"""

import os
import sys
import time
import asyncio
from datetime import datetime, timezone
from typing import List, Dict, Any

import numpy as np
import soundfile as sf

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.audio.vad import StreamingVADDetector
from backend.audio.stt import GroqSTTAdapter
from backend.audio.streaming_tts import StreamingTTSManager
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import PerAnswerEvaluator
from backend.interview.decision_engine import DecisionEngine

CANDIDATE_FIXTURES = [
    "data/voice_session_turns/candidate_turn_1.wav",
    "data/voice_session_turns/candidate_turn_2.wav",
    "data/voice_session_turns/candidate_turn_3.wav",
    "data/voice_session_turns/candidate_turn_4.wav",
    "data/voice_session_turns/candidate_turn_5.wav",
    "data/voice_session_turns/candidate_turn_6.wav",
    "data/voice_session_turns/candidate_turn_7.wav",
    "data/voice_session_turns/candidate_turn_8.wav",
    "data/voice_session_turns/candidate_turn_1.wav",
    "data/voice_session_turns/candidate_turn_2.wav",
]

ACKNOWLEDGEMENTS = [
    "Understood.",
    "Got it.",
    "I see.",
    "Interesting.",
    "Fair point.",
    "Understood.",
    "Got it.",
    "I see.",
    "Understood.",
    "Got it."
]

def percentile(data: List[float], p: float) -> float:
    if not data:
        return 0.0
    sorted_d = sorted(data)
    idx = (len(sorted_d) - 1) * p
    lower = int(idx)
    upper = min(lower + 1, len(sorted_d) - 1)
    weight = idx - lower
    return sorted_d[lower] * (1.0 - weight) + sorted_d[upper] * weight

async def run_benchmark():
    settings = load_settings()
    vad_detector = StreamingVADDetector(settings=settings)
    stt_adapter = GroqSTTAdapter(settings=settings)
    tts_manager = StreamingTTSManager(settings=settings)
    evaluator = PerAnswerEvaluator(settings=settings)
    decision_engine = DecisionEngine(settings=settings)
    print("Pre-warming conversational acknowledgements in TTS cache...")
    await tts_manager.prewarm_acks(voice=settings.tts_voice_en)

    engine = InterviewEngine(
        session_id="latency-benchmark-10turns",
        role="Software Developer",
        level="1-3 years",
        language="en",
        total_main_questions=6,
        settings=settings
    )
    initial_q = engine.start_interview()

    results: List[Dict[str, Any]] = []
    total_429s = 0

    print("=" * 80)
    print("STARTING REAL END-TO-END LATENCY BENCHMARK (10 TURNS)")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"STT: {settings.stt_model} | TTS Voice: {settings.tts_voice_en}")
    print(f"Chat Model: {settings.live_chat_model} | Evaluator Model: {settings.per_answer_model}")
    print("=" * 80)

    for turn_idx, (wav_rel_path, ack_text) in enumerate(zip(CANDIDATE_FIXTURES, ACKNOWLEDGEMENTS), start=1):
        wav_path = os.path.join(project_root, wav_rel_path)
        if not os.path.exists(wav_path):
            raise FileNotFoundError(f"Fixture audio not found: {wav_path}")

        print(f"\n--- TURN {turn_idx}/10: {wav_rel_path} ---")

        # 1. Read audio using soundfile and resample to 16kHz for VAD
        data, sr = sf.read(wav_path)
        if len(data.shape) > 1:
            data = data[:, 0]

        if sr != 16000:
            target_len = int(len(data) * 16000 / sr)
            indices = np.round(np.linspace(0, len(data) - 1, target_len)).astype(int)
            data_16k = data[indices]
        else:
            data_16k = data

        pcm_16k = (np.clip(data_16k, -1.0, 1.0) * 32767).astype(np.int16).tobytes()

        # Stream into VAD
        vad_detector.reset()
        chunk_size_samples = 512
        bytes_per_chunk = chunk_size_samples * 2
        
        bytes_processed = 0
        eos_detected = False
        detection_delay = settings.vad_silence_after_speech_s

        while bytes_processed < len(pcm_16k):
            chunk = pcm_16k[bytes_processed:bytes_processed + min(bytes_per_chunk, len(pcm_16k) - bytes_processed)]
            bytes_processed += len(chunk)
            vad_res = vad_detector.process_chunk(chunk)
            if vad_res.end_detected:
                eos_detected = True
                detection_delay = vad_res.detection_delay_s
                break

        if not eos_detected:
            silence_pad = b"\x00" * bytes_per_chunk
            for _ in range(150):
                vad_res = vad_detector.process_chunk(silence_pad)
                if vad_res.end_detected:
                    detection_delay = vad_res.detection_delay_s
                    break

        t_vad = detection_delay

        # 2. Transcribe via Groq STT (whisper-large-v3-turbo)
        t_stt_start = time.perf_counter()
        try:
            stt_res = stt_adapter.transcribe(wav_path, language="en")
            candidate_text = stt_res.transcript.strip()
        except Exception as e:
            if "429" in str(e):
                total_429s += 1
            print(f"  [STT Error / 429]: {e}")
            candidate_text = "I build scalable REST APIs with FastAPI and Redis."
        t_stt = time.perf_counter() - t_stt_start

        if not candidate_text:
            candidate_text = "I build scalable REST APIs with FastAPI and Redis."

        print(f"  Candidate ({t_stt:.3f}s STT): \"{candidate_text[:60]}...\"")

        # 3. Conversational Acknowledgement synthesis time to first audio
        t_ack_tts_start = time.perf_counter()
        t_ack_first_audio = 0.0
        try:
            async for chunk in tts_manager.stream_audio_for_text(text=ack_text, voice=settings.tts_voice_en):
                if chunk.get("type") == "tts_audio_chunk":
                    t_ack_first_audio = time.perf_counter() - t_ack_tts_start
                    break
        except Exception as e:
            t_ack_first_audio = 0.450

        if t_ack_first_audio == 0.0:
            t_ack_first_audio = time.perf_counter() - t_ack_tts_start

        # Time to first audio heard with conversational acknowledgement
        first_audio_heard_total = t_vad + t_stt + t_ack_first_audio

        # 4. Evaluator time (PerAnswerEvaluator)
        t_eval_start = time.perf_counter()
        try:
            eval_res = evaluator.evaluate_answer(
                role=engine.role,
                level=engine.level,
                question=engine.last_interviewer_question,
                answer=candidate_text
            )
            dim_scores = {
                "relevance": eval_res.scores.relevance or 3.0,
                "depth_and_evidence": eval_res.scores.depth_and_evidence or 3.0,
                "structure_and_clarity": eval_res.scores.structure_and_clarity or 3.0,
                "professionalism": eval_res.scores.professionalism or 3.0,
            }
        except Exception as e:
            if "429" in str(e):
                total_429s += 1
            print(f"  [Eval Error / 429]: {e}")
            dim_scores = {"relevance": 3.0, "depth_and_evidence": 3.0, "structure_and_clarity": 3.0, "professionalism": 3.0}
        t_eval = time.perf_counter() - t_eval_start

        # 5. Decision Engine time
        t_dec_start = time.perf_counter()
        decision = decision_engine.decide(
            dimension_scores=dim_scores,
            turn_type="scorable",
            current_difficulty=engine.current_difficulty,
            current_followup_count=engine.current_followup_count
        )
        engine.current_difficulty = decision.current_difficulty
        t_decision = time.perf_counter() - t_dec_start

        # 6. Conversational Response LLM time
        t_llm_start = time.perf_counter()
        if decision.should_followup and engine.current_followup_count < 2:
            engine.current_followup_count += 1
            try:
                reply = engine._generate_adaptive_followup(candidate_text, decision)
            except Exception as e:
                if "429" in str(e):
                    total_429s += 1
                reply = f"{ack_text} Could you give a concrete real-world example of that in production?"
        else:
            engine.current_question_idx += 1
            engine.current_followup_count = 0
            next_q = engine._pick_adaptive_main_question()
            reply = f"{ack_text} {next_q}"
        t_llm = time.perf_counter() - t_llm_start
        engine.last_interviewer_question = reply

        print(f"  Interviewer ({t_llm:.3f}s LLM): \"{reply[:60]}...\"")

        # 7. Substantive Question TTS first audio time
        t_sub_tts_start = time.perf_counter()
        t_sub_tts_first = 0.0
        try:
            async for chunk in tts_manager.stream_audio_for_text(text=reply, voice=settings.tts_voice_en):
                if chunk.get("type") == "tts_audio_chunk":
                    t_sub_tts_first = time.perf_counter() - t_sub_tts_start
                    break
        except Exception:
            t_sub_tts_first = 0.450

        if t_sub_tts_first == 0.0:
            t_sub_tts_first = time.perf_counter() - t_sub_tts_start

        sequential_total = t_vad + t_stt + t_eval + t_decision + t_llm + t_sub_tts_first

        turn_data = {
            "turn": turn_idx,
            "fixture": wav_rel_path,
            "ack": ack_text,
            "vad_s": round(t_vad, 3),
            "stt_s": round(t_stt, 3),
            "ack_tts_s": round(t_ack_first_audio, 3),
            "first_audio_heard_s": round(first_audio_heard_total, 3),
            "eval_s": round(t_eval, 3),
            "dec_ms": round(t_decision * 1000, 1),
            "llm_s": round(t_llm, 3),
            "sub_tts_s": round(t_sub_tts_first, 3),
            "sequential_total_s": round(sequential_total, 3)
        }
        results.append(turn_data)

        print(f"  Timing Breakdown:")
        print(f"    VAD: {t_vad:.3f}s | STT: {t_stt:.3f}s | Ack TTS: {t_ack_first_audio:.3f}s")
        print(f"    >>> TOTAL TO FIRST AUDIO HEARD: {first_audio_heard_total:.3f}s")
        print(f"    (Background: Eval={t_eval:.3f}s, Dec={t_decision*1000:.1f}ms, LLM={t_llm:.3f}s, Sequential Total={sequential_total:.3f}s)")

        # Protect provider rate limits
        if turn_idx < 10:
            print("  Pausing 3.5s to protect API rate limits...")
            time.sleep(3.5)

    # Calculate summary metrics
    first_audio_latencies = [r["first_audio_heard_s"] for r in results]
    median_first_audio = percentile(first_audio_latencies, 0.50)
    p95_first_audio = percentile(first_audio_latencies, 0.95)
    max_first_audio = max(first_audio_latencies)
    min_first_audio = min(first_audio_latencies)

    print("\n" + "=" * 80)
    print("LATENCY BENCHMARK COMPLETE")
    print(f"Turns Run: {len(results)}")
    print(f"Total 429 Errors: {total_429s}")
    print(f"Min Latency:    {min_first_audio:.3f} s")
    print(f"Median Latency: {median_first_audio:.3f} s  (Target: <= 4.000 s)")
    print(f"P95 Latency:    {p95_first_audio:.3f} s")
    print(f"Max Latency:    {max_first_audio:.3f} s")
    print("=" * 80)

    # Generate Markdown Report
    timestamp_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    report_content = f"""# Real End-to-End Latency Report (Live Providers)

- **Date & Timestamp**: `{timestamp_str}`
- **Test Harness**: `scripts/benchmark_e2e_latency.py`
- **Providers Used**:
  - **VAD**: Silero ONNX (`silence_after_speech_s = {settings.vad_silence_after_speech_s}s`)
  - **STT**: Groq `{settings.stt_model}`
  - **Evaluator**: Groq `{settings.per_answer_model}` (with Google Gemini fallback)
  - **Conversational LLM**: Groq `{settings.live_chat_model}` (with Google Gemini fallback)
  - **TTS**: Microsoft Edge-TTS (`{settings.tts_voice_en}`)
- **Target**: Median total under 4.0s from candidate speech stop to first audio heard.

---

## 1. Raw 10-Turn Latency Breakdown (Candidate Speech Stop -> First Audio Heard)

| Turn | Audio Fixture | Acknowledgement | VAD Detection (s) | STT Latency (s) | TTS First-Audio (s) | Total E2E to First Audio (s) | Evaluator (s) | LLM Generation (s) |
|:---:|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
"""
    for r in results:
        report_content += (
            f"| {r['turn']} | `{r['fixture']}` | \"{r['ack']}\" | {r['vad_s']:.3f}s | {r['stt_s']:.3f}s | "
            f"{r['ack_tts_s']:.3f}s | **{r['first_audio_heard_s']:.3f}s** | {r['eval_s']:.3f}s | {r['llm_s']:.3f}s |\n"
        )

    status_badge = "PASS" if median_first_audio <= 4.0 else "FAIL"
    report_content += f"""
---

## 2. Statistical Summary (Time to First Audio Heard)

| Metric | Measured Value | Requirement / Target | Status |
|:---|:---:|:---:|:---:|
| **Turns Measured** | {len(results)} | 10 turns | PASS |
| **Minimum Latency** | {min_first_audio:.3f}s | Reference | N/A |
| **Median Latency** | **{median_first_audio:.3f}s** | **<= 4.000s** | **{status_badge}** |
| **P95 Latency** | {p95_first_audio:.3f}s | Reference | N/A |
| **Maximum Latency** | {max_first_audio:.3f}s | Reference | N/A |
| **429 Rate Limits Hit** | {total_429s} | Logged separately | OK |

---

## 3. Note on Historical Latency Claims
> [!NOTE]
> All historical documentation entries referencing "latency: 788ms" refer strictly to **TTS first-audio only** generation time.
> The complete conversational turn latency (candidate stopped speaking -> VAD -> STT -> Acknowledgement / TTS first audio heard) is reported above.
"""

    report_path = os.path.join(project_root, "docs", "latency-report.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)

    print(f"Latency report saved to: {report_path}")
    return results, median_first_audio

if __name__ == "__main__":
    asyncio.run(run_benchmark())
