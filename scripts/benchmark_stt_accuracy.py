import os
import sys
import time
import argparse

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import sounddevice as sd
import soundfile as sf
from backend.config import load_settings
from backend.audio.stt import GroqSTTAdapter

DEFAULT_ENGLISH_PHRASES = [
    "Tell me about your experience with microservices architecture and Docker.",
    "I optimized the SQL queries using indexing which reduced latency by fifty percent.",
    "How do you handle asynchronous background tasks using Celery or Redis?",
    "We implemented JWT authentication with role-based access control for security.",
    "My major strength is debugging production issues under tight deadlines."
]

DEFAULT_HINGLISH_PHRASES = [
    "Mera main focus backend APIs aur database optimization pe raha hai.",
    "Humne monolithic architecture ko microservices mein break kiya tha.",
    "Production deployment ke time memory leak debug karne ke liye logs check kiye.",
    "Main mostly FastAPI aur PostgreSQL use karta hoon scalable services ke liye.",
    "Aapka question samajh gaya chaliye main approach explain karta hoon."
]

def run_accuracy_benchmark(lang="en", phrases=None, duration=4):
    settings = load_settings()
    stt_adapter = GroqSTTAdapter(settings=settings)

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data", "accuracy_tests")
    os.makedirs(data_dir, exist_ok=True)

    if lang == "hi":
        target_phrases = phrases or DEFAULT_HINGLISH_PHRASES
        label = "HINGLISH"
        stt_lang = "hi"
    else:
        target_phrases = phrases or DEFAULT_ENGLISH_PHRASES
        label = "ENGLISH (INDIAN ACCENT)"
        stt_lang = "en"

    print("\n" + "=" * 75)
    print(f">>> SPEECH-TO-TEXT ACCURACY BENCHMARK: {label} (5 PHRASES) <<<")
    print("=" * 75)
    print("For each phrase: A countdown will appear. Read the phrase out loud clearly.")
    print("=" * 75)

    results = []

    for i, target in enumerate(target_phrases, start=1):
        print(f"\n[{i}/{len(target_phrases)}] Target Phrase to speak:")
        print(f">>> \"{target}\"")
        print("-" * 50)
        
        for c in range(2, 0, -1):
            print(f"Speaking in {c}...")
            time.sleep(1)

        print(f"[*** SPEAK PHRASE {i} NOW ({duration}s) ***]")
        samplerate = 16000
        recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='float32')
        sd.wait()
        print("[✔] Recorded. Transcribing with Groq Whisper...")

        wav_path = os.path.join(data_dir, f"{lang}_phrase_{i}.wav")
        sf.write(wav_path, recording.flatten(), samplerate)

        t0 = time.perf_counter()
        stt_res = stt_adapter.transcribe(wav_path, language=stt_lang)
        elapsed = time.perf_counter() - t0

        heard = stt_res.transcript if stt_res.is_speech_detected else "[No Speech Detected]"
        print(f"Heard by STT: \"{heard}\" ({elapsed:.2f}s)")

        results.append({
            "idx": i,
            "target": target,
            "heard": heard,
            "latency": elapsed
        })
        time.sleep(1)

    print("\n" + "=" * 75)
    print(f"ACCURACY COMPARISON TABLE: {label}")
    print("=" * 75)
    print(f"{'#':<3} | {'What you said (Target)':<40} | {'What STT heard':<40} | {'Latency'}")
    print("-" * 95)
    for r in results:
        print(f"{r['idx']:<3} | {r['target'][:38]:<40} | {r['heard'][:38]:<40} | {r['latency']:.2f}s")
    print("=" * 75)

    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["en", "hi"], default="en")
    parser.add_argument("--duration", type=int, default=4)
    args = parser.parse_args()
    run_accuracy_benchmark(args.lang, duration=args.duration)
