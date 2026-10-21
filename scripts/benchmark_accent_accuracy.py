import os
import sys
import time
import asyncio

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import edge_tts
from backend.config import load_settings
from backend.audio.stt import GroqSTTAdapter

ENGLISH_PHRASES = [
    "Tell me about your experience with microservices architecture and Docker.",
    "I optimized the SQL queries using indexing which reduced latency by fifty percent.",
    "How do you handle asynchronous background tasks using Celery or Redis?",
    "We implemented JWT authentication with role-based access control for security.",
    "My major strength is debugging production issues under tight deadlines."
]

HINGLISH_PHRASES = [
    "Mera main focus backend APIs aur database optimization pe raha hai.",
    "Humne monolithic architecture ko microservices mein break kiya tha.",
    "Production deployment ke time memory leak debug karne ke liye logs check kiye.",
    "Main mostly FastAPI aur PostgreSQL use karta hoon scalable services ke liye.",
    "Aapka question samajh gaya chaliye main approach explain karta hoon."
]

async def benchmark_set(phrases, voice, lang_code, label):
    settings = load_settings()
    stt_adapter = GroqSTTAdapter(settings=settings)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    temp_dir = os.path.join(base_dir, "data", "accuracy_benchmarks")
    os.makedirs(temp_dir, exist_ok=True)

    print("\n" + "=" * 80)
    print(f"BENCHMARKING STT ACCURACY: {label} (5 Phrases)")
    print(f"Voice Engine: {voice}")
    print("=" * 80)

    results = []

    for i, target_text in enumerate(phrases, start=1):
        wav_path = os.path.join(temp_dir, f"{lang_code}_sample_{i}.wav")
        
        # 1. Synthesize audio with native Indian accent / Hindi neural voice
        comm = edge_tts.Communicate(target_text, voice)
        await comm.save(wav_path)

        # 2. Transcribe via Groq Whisper
        t0 = time.perf_counter()
        stt_res = stt_adapter.transcribe(wav_path, language=lang_code)
        latency = time.perf_counter() - t0

        heard_text = stt_res.transcript.strip()

        # Simple normalized comparison (lowercase, strip trailing punctuation)
        norm_target = target_text.lower().replace(".", "").replace(",", "").strip()
        norm_heard = heard_text.lower().replace(".", "").replace(",", "").strip()
        is_exact = norm_target == norm_heard

        results.append({
            "idx": i,
            "target": target_text,
            "heard": heard_text,
            "latency": latency,
            "exact_match": is_exact
        })

    print(f"\n{'-' * 95}")
    print(f"{'#':<3} | {'What was spoken / typed (Target)':<45} | {'What STT heard':<42}")
    print(f"{'-' * 95}")
    for r in results:
        match_icon = "[EXACT MATCH]" if r["exact_match"] else "[CLOSE]"
        print(f"{r['idx']:<3} | {r['target']:<45} | {r['heard']:<42}")
    print(f"{'-' * 95}")

    return results

async def main():
    en_results = await benchmark_set(ENGLISH_PHRASES, "en-IN-NeerjaNeural", "en", "ENGLISH (INDIAN ACCENT)")
    hi_results = await benchmark_set(HINGLISH_PHRASES, "hi-IN-SwaraNeural", "hi", "HINGLISH")

if __name__ == "__main__":
    asyncio.run(main())
