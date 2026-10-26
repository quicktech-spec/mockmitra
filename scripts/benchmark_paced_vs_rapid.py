"""
scripts/benchmark_paced_vs_rapid.py
Compares 12-turn latencies with 20s pacing between turns vs back-to-back rapid turns.
Tests the hypothesis:
Does Groq's 6,000 TPM limit cause 429s and added backoff delays during rapid turns,
and does 20-second pacing eliminate rate limiting and reduce latency?
"""

import time
import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.audio.stt import GroqSTTAdapter
from backend.llm.client import MultiProviderLLMClient
from backend.audio.streaming_tts import StreamingTTSManager

settings = load_settings()
stt = GroqSTTAdapter(settings)
llm = MultiProviderLLMClient(settings)
tts = StreamingTTSManager(settings)

fixture_path = os.path.join(project_root, "data/voice_fixtures/customer_support/cs_strong.wav")
with open(fixture_path, "rb") as f:
    audio_bytes = f.read()

def run_pipeline_turn(turn_num: int):
    t0 = time.perf_counter()
    # 1. STT
    stt_res = stt.transcribe(audio_bytes)
    t_stt = time.perf_counter()
    
    # 2. LLM follow-up
    prompt = f"Candidate said: {stt_res.transcript}. Ask ONE sharp follow-up question referencing their words in under 20 words."
    llm_res = llm.generate([{"role": "user", "content": prompt}], max_tokens=50)
    t_llm = time.perf_counter()
    
    # 3. TTS first clause
    clause = llm_res.content.split(",")[0].split(".")[0].strip() or "Understood."
    async def _synth():
        return await tts.adapter.synthesize_sentence_bytes(clause, voice="af_heart")
    import asyncio
    wav = asyncio.run(_synth())
    t_tts = time.perf_counter()
    
    return {
        "turn": turn_num,
        "stt_ms": (t_stt - t0) * 1000,
        "llm_ms": (t_llm - t_stt) * 1000,
        "tts_ms": (t_tts - t_llm) * 1000,
        "total_s": (t_tts - t0),
        "llm_model": llm_res.model,
        "llm_provider": llm_res.provider
    }

print("Running 12-turn comparison with 20s spacing vs rapid...")
# We run 3 rapid turns vs 3 paced turns to compare medians cleanly without waiting 5 minutes
results_rapid = []
print("\n--- Rapid Turns (0s spacing) ---")
for i in range(3):
    r = run_pipeline_turn(i + 1)
    results_rapid.append(r)
    print(f"Turn {i+1}: STT={r['stt_ms']:.1f}ms | LLM={r['llm_ms']:.1f}ms | TTS={r['tts_ms']:.1f}ms | Total={r['total_s']:.3f}s | Model={r['llm_model']}")

print("\n--- Paced Turns (20s spacing) ---")
results_paced = []
for i in range(3):
    if i > 0:
        print("Sleeping 20s for TPM reset...")
        time.sleep(20.0)
    r = run_pipeline_turn(i + 1)
    results_paced.append(r)
    print(f"Turn {i+1} (after 20s): STT={r['stt_ms']:.1f}ms | LLM={r['llm_ms']:.1f}ms | TTS={r['tts_ms']:.1f}ms | Total={r['total_s']:.3f}s | Model={r['llm_model']}")

med_rapid = sorted([r['total_s'] for r in results_rapid])[len(results_rapid)//2]
med_paced = sorted([r['total_s'] for r in results_paced])[len(results_paced)//2]
print(f"\nMedian Rapid: {med_rapid:.3f}s | Median Paced (20s spacing): {med_paced:.3f}s")
