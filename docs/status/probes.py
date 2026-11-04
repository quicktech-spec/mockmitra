import os
import sys
import time
import math
import io
import asyncio
import numpy as np
import soundfile as sf

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO_ROOT)

def run_probes():
    print("=" * 70)
    print("QUALITY PROBES (STT, TTS, EVALUATOR)")
    print("=" * 70)

    # 1. STT Probe
    print("\n--- 1. STT QUALITY PROBE ---")
    from backend.audio.stt import GroqSTTAdapter
    from scripts.wer import compute_wer
    stt = GroqSTTAdapter()
    wav_path = os.path.join(REPO_ROOT, "data", "voice_fixtures", "customer_support", "cs_strong.wav")
    ref_text = (
        "When handling an upset customer, I listen actively without interrupting, validate their frustration, "
        "and take complete ownership. I check our ticket history and system logs to identify the root cause, "
        "provide a transparent resolution timeline, and follow up within one hour."
    )
    with open(wav_path, "rb") as f:
        audio_bytes = f.read()

    t0 = time.perf_counter()
    stt_res = stt.transcribe(audio_bytes)
    stt_dur = time.perf_counter() - t0
    hyp_text = stt_res.transcript
    wer_res = compute_wer(ref_text, hyp_text)
    print(f"STT Latency : {stt_dur:.2f}s")
    print(f"Hypothesis  : {hyp_text}")
    print(f"WER         : {wer_res['wer_percent']:.1f}% (sub={wer_res['substitutions']}, del={wer_res['deletions']}, ins={wer_res['insertions']})")

    # 2. TTS Probe
    print("\n--- 2. TTS QUALITY PROBE ---")
    from backend.audio.tts import KokoroTTSAdapter
    tts = KokoroTTSAdapter()
    text_20 = "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership of the situation."
    words = text_20.split()
    print(f"Input text  : '{text_20}' ({len(words)} words)")
    t0 = time.perf_counter()
    wav_bytes = asyncio.run(tts.synthesize_sentence_bytes(text_20))
    tts_wall = time.perf_counter() - t0

    data, sample_rate = sf.read(io.BytesIO(wav_bytes))
    audio_dur = len(data) / sample_rate
    rtf = tts_wall / audio_dur if audio_dur > 0 else 0
    norm_samples = data.astype(np.float32)
    peak_norm = np.max(np.abs(norm_samples))
    peak_dbfs = 20 * math.log10(peak_norm) if peak_norm > 0 else -100.0
    has_clipping = bool(peak_norm >= 0.9999)
    print(f"Duration    : {audio_dur:.2f}s (wall clock: {tts_wall:.2f}s)")
    print(f"RTF         : {rtf:.3f}")
    print(f"Peak dBFS   : {peak_dbfs:.2f} dBFS")
    print(f"Clipping    : {has_clipping}")

    # 3. Evaluator Probe
    print("\n--- 3. EVALUATOR QUALITY PROBE ---")
    from backend.interview.evaluator import PerAnswerEvaluator, likert_1_5_to_0_10
    evaluator = PerAnswerEvaluator()
    q_text = "Walk me through how you de-escalate an upset customer."
    fixtures_text = {
        "strong": (
            "When handling an upset customer, I listen actively without interrupting, validate their frustration, "
            "and take complete ownership. I check our ticket history and system logs to identify the root cause, "
            "provide a transparent resolution timeline, and follow up within one hour."
        ),
        "mediocre": (
            "I apologize to the customer for the inconvenience and tell them I will try my best to help them. "
            "I check their account in the dashboard, and if it is too difficult I escalate the ticket to my supervisor."
        ),
        "weak": (
            "I don't know, customers are angry all the time so I just tell them company policy says no refunds and ask them to call back later."
        ),
        "offtopic": (
            "On weekends I really enjoy playing cricket with my friends in the park and cooking Italian pasta for dinner."
        )
    }

    scores = {}
    models_used = {}
    for name, ans in fixtures_text.items():
        t0 = time.perf_counter()
        rep = evaluator.evaluate_answer(
            role="customer_support",
            level="1-3 years",
            question=q_text,
            answer=ans
        )
        dur = time.perf_counter() - t0
        sb = rep.scores
        score_10 = None
        if sb.overall is not None and sb.overall > 0:
            score_10 = round(likert_1_5_to_0_10(sb.overall), 1) if sb.overall <= 5.0 else round(sb.overall, 1)
        else:
            dims = [sb.relevance, sb.depth_and_evidence, sb.structure_and_clarity, sb.professionalism]
            valid_dims = [d for d in dims if d is not None]
            if valid_dims:
                mean_5 = sum(valid_dims) / len(valid_dims)
                conv = likert_1_5_to_0_10(mean_5)
                score_10 = round(conv, 1) if conv is not None else 0.0
            else:
                score_10 = 0.0

        mdl = rep.model_used
        scores[name] = score_10
        models_used[name] = mdl
        print(f"  {name:10} | score={score_10:4.1f}/10.0 | model={mdl} | dur={dur:.2f}s")

    s_str = scores["strong"]
    s_med = scores["mediocre"]
    s_weak = scores["weak"]
    s_off = scores["offtopic"]

    bands_ok = (s_str >= 6.0) and (2.0 <= s_med <= 6.5) and (s_weak <= 2.0) and (s_off <= 2.0)
    order_ok = (s_str > s_med > s_weak)

    print(f"\nBands check (strong>=6.0, med 2.0-6.5, weak<=2.0, offtopic<=2.0): {'PASS' if bands_ok else 'FAIL'}")
    print(f"Ordering check (strong > med > weak): {'PASS' if order_ok else 'FAIL'}")

if __name__ == "__main__":
    run_probes()
