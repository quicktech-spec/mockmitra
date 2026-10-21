import os
import sys
import time
import asyncio
import argparse

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import sounddevice as sd
import soundfile as sf
from backend.config import load_settings
from backend.audio.stt import GroqSTTAdapter
from backend.audio.tts import EdgeTTSAdapter
from backend.llm.client import MultiProviderLLMClient

async def run_loop(mode="en"):
    settings = load_settings()
    stt_adapter = GroqSTTAdapter(settings=settings)
    llm_client = MultiProviderLLMClient(settings=settings)
    tts_adapter = EdgeTTSAdapter(settings=settings)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(os.path.join(base_dir, "data"), exist_ok=True)

    if mode == "hi":
        mode_label = "HINGLISH"
        suggested_phrase = "Mera backend development mein 3 saal ka experience hai, mostly Python aur database optimization pe kaam kiya hai."
        system_prompt = (
            "You are an encouraging, expert technical interviewer. The candidate is speaking in Hinglish (Hindi + English). "
            "Respond naturally in friendly conversational Hinglish in exactly 2 concise sentences (under 35 words), "
            "acknowledging their experience and asking one sharp follow-up technical question."
        )
        voice = settings.tts_voice_hi
        out_wav = os.path.join(base_dir, "data", "full_loop_hi_in.wav")
        out_mp3 = os.path.join(base_dir, "data", "full_loop_hi_out.mp3")
    else:
        mode_label = "ENGLISH (INDIAN ACCENT)"
        suggested_phrase = "I have five years of experience in backend development building scalable REST APIs with Python and FastAPI."
        system_prompt = (
            "You are an expert technical interviewer. The candidate is answering an introductory interview question. "
            "Respond in clear, professional English in exactly 2 concise sentences (under 35 words), "
            "acknowledging their background and asking one sharp follow-up technical question."
        )
        voice = settings.tts_voice_en
        out_wav = os.path.join(base_dir, "data", "full_loop_en_in.wav")
        out_mp3 = os.path.join(base_dir, "data", "full_loop_en_out.mp3")

    print("\n" + "=" * 65)
    print(f">>> FULL VOICE LOOP BENCHMARK: {mode_label} <<<")
    print("=" * 65)
    print(f"Suggested sentence to speak:\n\"{suggested_phrase}\"")
    print("-" * 65)

    # 1. Countdown & Mic Recording
    for i in range(3, 0, -1):
        print(f"Recording in {i}...")
        time.sleep(1)

    print("\n" + "*" * 65)
    print(f"[*** SPEAK NOW ({mode_label}) - 5 SECONDS ***]")
    print("*" * 65 + "\n")

    duration = 5
    samplerate = 16000
    recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='float32')
    sd.wait()
    print("[✔] Audio captured! Processing pipeline...\n")
    sf.write(out_wav, recording.flatten(), samplerate)

    # START TIMING TURNAROUND LATENCY (from end of speech to audio playback)
    t_pipeline_start = time.perf_counter()

    # Stage 1: Speech-to-Text (STT)
    t0_stt = time.perf_counter()
    stt_result = stt_adapter.transcribe(out_wav)
    t_stt = time.perf_counter() - t0_stt

    if not stt_result.is_speech_detected:
        print(f"[STT Error] {stt_result.error}")
        return False

    print(f"[Stage 1: STT]      {t_stt:.2f}s | Lang: {stt_result.language} | User: \"{stt_result.transcript}\"")

    # Stage 2: LLM Generation
    t0_llm = time.perf_counter()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": stt_result.transcript}
    ]
    llm_resp = llm_client.generate(messages)
    t_llm = time.perf_counter() - t0_llm
    print(f"[Stage 2: LLM]      {t_llm:.2f}s | {llm_resp.provider} ({llm_resp.model}) | AI: \"{llm_resp.content}\"")

    # Stage 3: Text-to-Speech (TTS)
    t0_tts = time.perf_counter()
    tts_result = await tts_adapter.synthesize(llm_resp.content, voice=voice, output_path=out_mp3)
    t_tts = time.perf_counter() - t0_tts
    print(f"[Stage 3: TTS]      {t_tts:.2f}s | Voice: {tts_result.voice} | Size: {tts_result.file_size_bytes} bytes")

    # Total Pipeline Latency
    t_total = time.perf_counter() - t_pipeline_start

    print("\n" + "=" * 65)
    print("PIPELINE LATENCY BREAKDOWN (Target: < 3.0s)")
    print("=" * 65)
    print(f"1. Speech-to-Text (STT):    {t_stt:.2f}s ({(t_stt/t_total)*100:.1f}%)")
    print(f"2. LLM Reasoning/Gen:       {t_llm:.2f}s ({(t_llm/t_total)*100:.1f}%)")
    print(f"3. Audio Synthesis (TTS):   {t_tts:.2f}s ({(t_tts/t_total)*100:.1f}%)")
    print("-" * 65)
    print(f"TOTAL TURNAROUND LATENCY:   {t_total:.2f}s")

    stages = [("STT (Groq Whisper)", t_stt), ("LLM (Groq Chat)", t_llm), ("TTS (EdgeTTS)", t_tts)]
    slowest_stage, slowest_time = max(stages, key=lambda x: x[1])

    if t_total <= 3.0:
        print(f"\n[PASS] Superb latency! Turnaround is UNDER the 3.0s target ({t_total:.2f}s).")
    else:
        print(f"\n[INFO] Turnaround is {t_total:.2f}s (exceeds 3.0s target by {t_total - 3.0:.2f}s).")
        print(f"Slowest stage: {slowest_stage} taking {slowest_time:.2f}s ({(slowest_time/t_total)*100:.1f}% of total).")
    print("=" * 65)

    print("\nPlaying synthesized AI voice response...")
    try:
        os.startfile(out_mp3)
    except Exception as e:
        print(f"Could not open media player: {e}")

    return True

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["en", "hi"], default="en")
    args = parser.parse_args()
    asyncio.run(run_loop(args.lang))
