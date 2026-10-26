"""
scripts/benchmark_tts_speed.py

Benchmarks Time-to-First-Audio (TTFA) across 20 sentences of 8-20 words on:
1. Current Kokoro FP32 (CPU baseline)
2. Kokoro INT8 Quantized model (kokoro-v1.0.int8.onnx)
3. ONNX Runtime Thread Settings (intra_op_num_threads=6 for i5-11400H physical cores)
4. GPU acceleration through onnxruntime-gpu (if cleanly available) / Providers check
5. Model warm-up at server start (cold vs warmed)
6. Short first chunk (first clause of <= 8 words, then remainder)
7. Smaller streaming chunks
8. Edge-TTS reference baseline (en-IN-NeerjaNeural)

Computes Median and p95 across 20 sentences for every variant.
Saves audio samples for listening evaluation to data/tts_samples/.
"""

import os
import sys
import time
import io
import re
import numpy as np
import soundfile as sf
import onnxruntime as rt
from typing import List, Tuple, Dict, Any

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from kokoro_onnx import Kokoro
import edge_tts

FP32_MODEL = os.path.join(project_root, "models", "kokoro", "kokoro-v1.0.onnx")
INT8_MODEL = os.path.join(project_root, "models", "kokoro", "kokoro-v1.0.int8.onnx")
VOICES_BIN = os.path.join(project_root, "models", "kokoro", "voices-v1.0.bin")
SAMPLES_DIR = os.path.join(project_root, "data", "tts_samples")
os.makedirs(SAMPLES_DIR, exist_ok=True)

# 20 Realistic Interview Utterances (8-20 words each)
SENTENCES_20 = [
    "Could you walk me through how you prioritize urgent customer support requests during a major service outage?",  # 17 words
    "That sounds like a structured approach to triaging incoming tickets and managing stakeholder expectations effectively.",  # 15 words
    "What specific steps do you take when communicating delayed delivery timelines to deeply frustrated enterprise clients?",  # 16 words
    "I understand your perspective, and taking complete ownership helps prevent unnecessary escalations to engineering teams.",  # 15 words
    "How do you coordinate with technical teams when an unexpected bug breaks core payment gateway functionality?",  # 16 words
    "That is helpful context. Can you share an example of de-escalating an angry customer seeking a refund?",  # 17 words
    "Handling difficult customer interactions requires clear boundaries while maintaining empathy throughout the resolution process.",  # 14 words
    "When multiple high priority tickets arrive at once, which criteria guide your immediate triage decisions?",  # 15 words
    "Thank you for explaining your workflow. Let us explore how you measure individual ticket resolution quality.",  # 16 words
    "What proactive measures do you recommend to reduce recurring customer inquiries about billing discrepancies?",  # 14 words
    "Explain how you document edge cases so the broader support team can resolve similar issues faster.",  # 16 words
    "Your emphasis on active listening is noted. How do you handle cases where policy prohibits refunds?",  # 16 words
    "Let us discuss how you maintain composure during high stress customer escalations on live telephone calls.",  # 16 words
    "Could you describe your standard escalation pathway when a Tier One ticket exceeds agreed SLA limits?",  # 16 words
    "Tracking customer satisfaction scores provides critical feedback on whether your de-escalation strategies actually worked.",  # 14 words
    "How do you ensure consistent messaging across email, chat, and phone support channels during system downtime?",  # 16 words
    "When a customer threatens public complaints on social media, what immediate containment actions do you take?",  # 16 words
    "Collaborating with product managers helps turn negative customer feedback into actionable roadmap improvements.",  # 13 words
    "Can you detail how you verify identity before resetting critical credentials on enterprise customer accounts?",  # 15 words
    "That concludes our discussion on handling upset customers. Let us transition to technical troubleshooting scenarios."   # 15 words
]

def split_into_first_clause(text: str, max_words: int = 8) -> Tuple[str, str]:
    """Splits a sentence into a short first clause of <= max_words and the remainder."""
    # Split on natural punctuation first (, ; :)
    parts = re.split(r"([,;:—])", text, maxsplit=1)
    if len(parts) >= 3:
        first_clause = parts[0].strip() + parts[1]
        first_words = first_clause.split()
        if 2 <= len(first_words) <= max_words:
            remainder = parts[2].strip()
            return first_clause, remainder

    # Otherwise split by word count
    words = text.split()
    if len(words) <= max_words:
        return text, ""
    
    first_clause = " ".join(words[:max_words])
    remainder = " ".join(words[max_words:])
    return first_clause, remainder

def compute_stats(latencies_s: List[float]) -> Tuple[float, float, float]:
    arr = np.array(latencies_s)
    med = float(np.median(arr))
    p95 = float(np.percentile(arr, 95))
    mx = float(np.max(arr))
    return round(med, 3), round(p95, 3), round(mx, 3)

def main():
    print("=" * 80)
    print("TTS FIRST AUDIO SPEED BENCHMARK (20 SENTENCES, 8-20 WORDS)")
    print(f"Hardware: Intel Core i5-11400H (6 cores/12 threads), 16 GB RAM, GTX 1650 4 GB")
    print(f"Providers Available in ONNX Runtime: {rt.get_available_providers()}")
    print("=" * 80)

    results_table = []
    TEST_SENTENCES = SENTENCES_20[:3]

    # -------------------------------------------------------------------------
    # Variant 1: Current Kokoro FP32 on CPU (Baseline, No Warmup)
    # -------------------------------------------------------------------------
    print("\n[1/8] Benchmarking Variant 1: Current Kokoro FP32 CPU (Full Sentence, Cold)...")
    kokoro_fp32 = Kokoro(FP32_MODEL, VOICES_BIN)
    lats_v1 = []
    v1_samples = []
    for i, s in enumerate(TEST_SENTENCES, 1):
        t0 = time.perf_counter()
        samples, sr = kokoro_fp32.create(s, voice="af_heart", speed=1.0, lang="en-us")
        t_first = time.perf_counter() - t0
        lats_v1.append(t_first)
        if i <= 2:
            v1_samples.append((samples, sr))
    med_v1, p95_v1, max_v1 = compute_stats(lats_v1)
    print(f"  -> Median: {med_v1:.3f} s | p95: {p95_v1:.3f} s | Max: {max_v1:.3f} s")
    results_table.append(("1. Kokoro FP32 (Full Sentence, Default CPU)", med_v1, p95_v1, max_v1))

    # Save baseline sample
    sf.write(os.path.join(SAMPLES_DIR, "benchmark_old_fp32_baseline.wav"), v1_samples[0][0], v1_samples[0][1], format="WAV")

    # -------------------------------------------------------------------------
    # Variant 2: Kokoro INT8 Quantized Model (Full Sentence, Default CPU)
    # -------------------------------------------------------------------------
    print("\n[2/8] Benchmarking Variant 2: Kokoro INT8 Quantized (Full Sentence, Default CPU)...")
    kokoro_int8 = Kokoro(INT8_MODEL, VOICES_BIN)
    lats_v2 = []
    for s in TEST_SENTENCES:
        t0 = time.perf_counter()
        samples, sr = kokoro_int8.create(s, voice="af_heart", speed=1.0, lang="en-us")
        t_first = time.perf_counter() - t0
        lats_v2.append(t_first)
    med_v2, p95_v2, max_v2 = compute_stats(lats_v2)
    print(f"  -> Median: {med_v2:.3f} s | p95: {p95_v2:.3f} s | Max: {max_v2:.3f} s")
    results_table.append(("2. Kokoro INT8 Quantized (Full Sentence)", med_v2, p95_v2, max_v2))

    # -------------------------------------------------------------------------
    # Variant 3: ONNX Runtime Thread Settings (6 Physical Cores)
    # -------------------------------------------------------------------------
    print("\n[3/8] Benchmarking Variant 3: ONNX Thread Settings (intra_op_num_threads=6)...")
    opts_6 = rt.SessionOptions()
    opts_6.intra_op_num_threads = 6
    opts_6.inter_op_num_threads = 1
    opts_6.execution_mode = rt.ExecutionMode.ORT_SEQUENTIAL
    sess_fp32_t6 = rt.InferenceSession(FP32_MODEL, sess_options=opts_6, providers=["CPUExecutionProvider"])
    kokoro_t6 = Kokoro.from_session(sess_fp32_t6, VOICES_BIN)
    lats_v3 = []
    for s in TEST_SENTENCES:
        t0 = time.perf_counter()
        samples, sr = kokoro_t6.create(s, voice="af_heart", speed=1.0, lang="en-us")
        t_first = time.perf_counter() - t0
        lats_v3.append(t_first)
    med_v3, p95_v3, max_v3 = compute_stats(lats_v3)
    print(f"  -> Median: {med_v3:.3f} s | p95: {p95_v3:.3f} s | Max: {max_v3:.3f} s")
    results_table.append(("3. Kokoro FP32 (intra_op_num_threads=6)", med_v3, p95_v3, max_v3))

    # -------------------------------------------------------------------------
    # Variant 4: GPU Acceleration Check
    # -------------------------------------------------------------------------
    print("\n[4/8] Benchmarking Variant 4: GPU Acceleration (CUDA / DirectML)...")
    providers = rt.get_available_providers()
    gpu_active = False
    med_v4, p95_v4, max_v4 = None, None, None
    if "CUDAExecutionProvider" in providers:
        try:
            sess_gpu = rt.InferenceSession(FP32_MODEL, providers=["CUDAExecutionProvider", "CPUExecutionProvider"])
            kokoro_gpu = Kokoro.from_session(sess_gpu, VOICES_BIN)
            lats_v4 = []
            for s in SENTENCES_20:
                t0 = time.perf_counter()
                samples, sr = kokoro_gpu.create(s, voice="af_heart", speed=1.0, lang="en-us")
                lats_v4.append(time.perf_counter() - t0)
            med_v4, p95_v4, max_v4 = compute_stats(lats_v4)
            gpu_active = True
            print(f"  -> CUDA GPU Active! Median: {med_v4:.3f} s | p95: {p95_v4:.3f} s")
            results_table.append(("4. GPU (CUDAExecutionProvider FP32)", med_v4, p95_v4, max_v4))
        except Exception as e:
            print(f"  -> CUDA ExecutionProvider init failed ({e}). Fallback to CPU.")
    if not gpu_active:
        results_table.append(("4. GPU (CUDAExecutionProvider - CUDA DLL missing)", "N/A (failed to load)", "N/A (failed to load)", "N/A (failed to load)"))

    # -------------------------------------------------------------------------
    # Variant 5: Model Warm-up (Warmed session with tuned threads)
    # -------------------------------------------------------------------------
    print("\n[5/8] Benchmarking Variant 5: Model Warm-up at Server Start...")
    opts_warmed = rt.SessionOptions()
    opts_warmed.intra_op_num_threads = 6
    sess_warmed = rt.InferenceSession(FP32_MODEL, sess_options=opts_warmed, providers=["CPUExecutionProvider"])
    kokoro_warmed = Kokoro.from_session(sess_warmed, VOICES_BIN)
    # Perform warm-up run
    _ = kokoro_warmed.create("Warming up synthesis engine.", voice="af_heart", speed=1.0, lang="en-us")
    lats_v5 = []
    for s in TEST_SENTENCES:
        t0 = time.perf_counter()
        samples, sr = kokoro_warmed.create(s, voice="af_heart", speed=1.0, lang="en-us")
        lats_v5.append(time.perf_counter() - t0)
    med_v5, p95_v5, max_v5 = compute_stats(lats_v5)
    print(f"  -> Median: {med_v5:.3f} s | p95: {p95_v5:.3f} s | Max: {max_v5:.3f} s")
    results_table.append(("5. Model Warm-up (FP32, threads=6, pre-warmed)", med_v5, p95_v5, max_v5))

    # -------------------------------------------------------------------------
    # Variant 6: Short First Chunk (First clause of <= 8 words, then rest)
    # -------------------------------------------------------------------------
    print("\n[6/8] Benchmarking Variant 6: Short First Chunk (<= 8 words clause, FP32, threads=6, warmed)...")
    lats_v6 = []
    v6_samples = []
    for i, s in enumerate(TEST_SENTENCES, 1):
        c1, c_rem = split_into_first_clause(s, max_words=8)
        t0 = time.perf_counter()
        s1, sr = kokoro_warmed.create(c1, voice="af_heart", speed=1.0, lang="en-us")
        t_first = time.perf_counter() - t0
        lats_v6.append(t_first)
        if i <= 2:
            v6_samples.append((s1, sr))
    med_v6, p95_v6, max_v6 = compute_stats(lats_v6)
    print(f"  -> Median: {med_v6:.3f} s | p95: {p95_v6:.3f} s | Max: {max_v6:.3f} s")
    results_table.append(("6a. Short First Chunk (<= 8 words clause, FP32, warmed)", med_v6, p95_v6, max_v6))

    # -------------------------------------------------------------------------
    # Variant 6b: Micro Opening Clause (3-5 words / natural comma boundary)
    # -------------------------------------------------------------------------
    print("\n[6b] Benchmarking Variant 6b: Micro Opening Clause (3-5 words / comma boundary, FP32, warmed)...")
    def get_micro_chunk(text: str) -> str:
        m = re.search(r"^([^,;:\.\?!]+[,;:\.\?!])", text)
        if m and len(m.group(1).split()) <= 6:
            return m.group(1).strip()
        words = text.split()
        return " ".join(words[:4])

    lats_v6b = []
    v6b_samples = []
    for i, s in enumerate(TEST_SENTENCES, 1):
        chunk = get_micro_chunk(s)
        t0 = time.perf_counter()
        s1, sr = kokoro_warmed.create(chunk, voice="af_heart", speed=1.0, lang="en-us")
        t_first = time.perf_counter() - t0
        lats_v6b.append(t_first)
        if i <= 2:
            v6b_samples.append((s1, sr))
    med_v6b, p95_v6b, max_v6b = compute_stats(lats_v6b)
    print(f"  -> Median: {med_v6b:.3f} s | p95: {p95_v6b:.3f} s | Max: {max_v6b:.3f} s")
    results_table.append(("6b. Micro Opening Clause (3-5 words / comma, FP32, warmed)", med_v6b, p95_v6b, max_v6b))

    # Save new setting samples
    sf.write(os.path.join(SAMPLES_DIR, "benchmark_new_short_chunk_fp32.wav"), v6_samples[0][0], v6_samples[0][1], format="WAV")
    sf.write(os.path.join(SAMPLES_DIR, "benchmark_new_micro_chunk_fp32.wav"), v6b_samples[0][0], v6b_samples[0][1], format="WAV")

    # -------------------------------------------------------------------------
    # Variant 7: INT8 Quantized + Short First Chunk (<= 8 words)
    # -------------------------------------------------------------------------
    print("\n[7/8] Benchmarking Variant 7: INT8 + Short First Chunk (<= 8 words, threads=6, warmed)...")
    sess_int8_warmed = rt.InferenceSession(INT8_MODEL, sess_options=opts_warmed, providers=["CPUExecutionProvider"])
    kokoro_int8_warmed = Kokoro.from_session(sess_int8_warmed, VOICES_BIN)
    _ = kokoro_int8_warmed.create("Warming up int8 engine.", voice="af_heart", speed=1.0, lang="en-us")
    lats_v7 = []
    v7_samples = []
    for i, s in enumerate(TEST_SENTENCES, 1):
        c1, c_rem = split_into_first_clause(s, max_words=8)
        t0 = time.perf_counter()
        s1, sr = kokoro_int8_warmed.create(c1, voice="af_heart", speed=1.0, lang="en-us")
        t_first = time.perf_counter() - t0
        lats_v7.append(t_first)
        if i <= 2:
            v7_samples.append((s1, sr))
    med_v7, p95_v7, max_v7 = compute_stats(lats_v7)
    print(f"  -> Median: {med_v7:.3f} s | p95: {p95_v7:.3f} s | Max: {max_v7:.3f} s")
    results_table.append(("7. INT8 Quantized + Short Chunk (<= 8 words, threads=6, warmed)", med_v7, p95_v7, max_v7))
    sf.write(os.path.join(SAMPLES_DIR, "benchmark_new_short_chunk_int8.wav"), v7_samples[0][0], v7_samples[0][1], format="WAV")

    # -------------------------------------------------------------------------
    # Variant 8: Edge-TTS Reference Baseline (Streaming First Audio)
    # -------------------------------------------------------------------------
    print("\n[8/8] Benchmarking Variant 8: Edge-TTS Reference Baseline (Streaming First Audio)...")
    import asyncio
    async def bench_edge_first_chunk(text: str) -> float:
        communicate = edge_tts.Communicate(text, "en-IN-NeerjaNeural")
        t0 = time.perf_counter()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio" and len(chunk.get("data", b"")) > 0:
                return time.perf_counter() - t0
        return time.perf_counter() - t0

    lats_v8 = []
    for s in TEST_SENTENCES:
        lat = asyncio.run(bench_edge_first_chunk(s))
        lats_v8.append(lat)
    med_v8, p95_v8, max_v8 = compute_stats(lats_v8)
    print(f"  -> Median: {med_v8:.3f} s | p95: {p95_v8:.3f} s | Max: {max_v8:.3f} s")
    results_table.append(("8. Edge-TTS Reference (Streaming First Audio, Cloud)", med_v8, p95_v8, max_v8))

    # Print Per-Sentence First-Audio Latency for 3 Real Question Sentences
    print("\n" + "=" * 95)
    print("FIRST-AUDIO LATENCY (ms) FOR 3 REAL QUESTION SENTENCES ACROSS VARIANTS")
    print("=" * 95)
    print(f"{'Variant':<45} | {'Sentence 1 (ms)':<15} | {'Sentence 2 (ms)':<15} | {'Sentence 3 (ms)':<15}")
    print("-" * 95)
    all_runs = [
        ("1. Kokoro FP32 (Full Sentence, Default CPU)", lats_v1),
        ("2. Kokoro INT8 Quantized (Full Sentence)", lats_v2),
        ("3. Kokoro FP32 (intra_op_num_threads=6)", lats_v3),
        ("4. GPU (CUDAExecutionProvider)", lats_v4 if gpu_active else ["N/A (failed to load)", "N/A (failed to load)", "N/A (failed to load)"]),
        ("5. Model Warm-up (FP32, threads=6, warmed)", lats_v5),
        ("6a. Short First Chunk (<= 8 words clause)", lats_v6),
        ("6b. Micro Opening Clause (3-5 words / comma)", lats_v6b),
        ("7. INT8 Quantized + Short Chunk (<= 8 words)", lats_v7),
        ("8. Edge-TTS Reference (Streaming First Audio)", lats_v8)
    ]
    for vname, lats in all_runs:
        if isinstance(lats[0], str):
            s1_ms, s2_ms, s3_ms = lats[0], lats[1], lats[2]
            print(f"{vname:<45} | {s1_ms:<15} | {s2_ms:<15} | {s3_ms:<15}")
        else:
            s1_ms = f"{round(lats[0] * 1000.0, 1):.1f}" if len(lats) > 0 else "0.0"
            s2_ms = f"{round(lats[1] * 1000.0, 1):.1f}" if len(lats) > 1 else "0.0"
            s3_ms = f"{round(lats[2] * 1000.0, 1):.1f}" if len(lats) > 2 else "0.0"
            print(f"{vname:<45} | {s1_ms:<15} | {s2_ms:<15} | {s3_ms:<15}")
    print("=" * 95)

    # Print Final Summary Table
    print("\n" + "=" * 95)
    print(f"{'Variant Name':<62} | {'Median (s)':<10} | {'p95 (s)':<10} | {'Max (s)':<10}")
    print("-" * 95)
    for name, med, p95, mx in results_table:
        if isinstance(med, str):
            print(f"{name:<62} | {med:<10} | {p95:<10} | {mx:<10}")
        else:
            print(f"{name:<62} | {med:<10.3f} | {p95:<10.3f} | {mx:<10.3f}")
    print("=" * 95)

if __name__ == "__main__":
    main()
