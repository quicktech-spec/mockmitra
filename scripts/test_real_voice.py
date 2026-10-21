import os
import sys
import time
import sounddevice as sd
import soundfile as sf
import numpy as np

# Ensure UTF-8 console output on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.audio.stt import GroqSTTAdapter
from backend.audio.vad import StreamingVADDetector
from backend.interview.evaluator import PerAnswerEvaluator
from scripts.wer import compute_wer

settings = load_settings()
stt_adapter = GroqSTTAdapter(settings=settings)
evaluator = PerAnswerEvaluator(settings=settings)

FIXTURES_VOICE_DIR = os.path.join(BASE_DIR, "data", "fixtures_voice")
os.makedirs(FIXTURES_VOICE_DIR, exist_ok=True)

# 3 sentences per dialect: Clean English, Grammar Mistakes, Hinglish
TEST_SUITE = [
    # 1. Clean English (3 sentences)
    {
        "id": "clean_1",
        "category": "Clean English",
        "sentence_num": 1,
        "lang_code": "en",
        "text": "I have two years of experience developing REST APIs using FastAPI and PostgreSQL, handling five hundred requests per second."
    },
    {
        "id": "clean_2",
        "category": "Clean English",
        "sentence_num": 2,
        "lang_code": "en",
        "text": "To prevent cascading failure during payment gateway timeouts, I implemented exponential backoff with jitter on the client."
    },
    {
        "id": "clean_3",
        "category": "Clean English",
        "sentence_num": 3,
        "lang_code": "en",
        "text": "We enforce eighty-five percent code coverage with pytest and run automated static analysis on every pull request."
    },

    # 2. English with Grammar Mistakes (3 sentences - identical technical meaning)
    {
        "id": "grammar_1",
        "category": "English with Grammar Mistakes",
        "sentence_num": 1,
        "lang_code": "en",
        "text": "I having two year experience develop REST API with FastAPI and PostgreSQL, handling five hundred request per second."
    },
    {
        "id": "grammar_2",
        "category": "English with Grammar Mistakes",
        "sentence_num": 2,
        "lang_code": "en",
        "text": "For preventing cascading failure when payment gateway timing out, I implementing exponential backoff with jitter on client."
    },
    {
        "id": "grammar_3",
        "category": "English with Grammar Mistakes",
        "sentence_num": 3,
        "lang_code": "en",
        "text": "We enforcing eighty-five percent code coverage with pytest and running automated static analysis on every pull request."
    },

    # 3. Hinglish (3 sentences - identical technical meaning in Roman script)
    {
        "id": "hinglish_1",
        "category": "Hinglish",
        "sentence_num": 1,
        "lang_code": "hi",
        "text": "Mera two years ka experience hai FastAPI aur PostgreSQL se REST API develop karne ka, aur hum five hundred requests per second handle karte the."
    },
    {
        "id": "hinglish_2",
        "category": "Hinglish",
        "sentence_num": 2,
        "lang_code": "hi",
        "text": "Payment gateway timeout ke time cascading failure avoid karne ke liye, maine client side pe exponential backoff with jitter implement kiya tha."
    },
    {
        "id": "hinglish_3",
        "category": "Hinglish",
        "sentence_num": 3,
        "lang_code": "hi",
        "text": "Hum pytest se eighty-five percent code coverage enforce karte hain aur har pull request pe automated static analysis run karte hain."
    }
]

def record_audio_with_vad(output_wav: str, max_duration: int = 15, samplerate: int = 16000) -> bool:
    """
    Streams audio from microphone through StreamingVADDetector.
    Stops recording automatically once end-of-speech (1.5s silence) is reached,
    or upon hitting max_duration.
    """
    detector = StreamingVADDetector(
        silence_after_speech_s=1.5,
        min_speech_duration_s=0.3,
        sample_rate=samplerate
    )
    chunk_samples = int(samplerate * 0.03) # 30ms chunks
    recorded_frames = []

    print(f"\n[Microphone Listening] Speak your sentence clearly now:")
    print("  (VAD is active: pause up to 1.5s to think, recording auto-stops when you finish)\n")

    stream = sd.InputStream(samplerate=samplerate, channels=1, dtype='int16')
    with stream:
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < max_duration:
            data, overflowed = stream.read(chunk_samples)
            recorded_frames.append(data.copy())
            res = detector.process_chunk(data.flatten())

            status_glyph = "🎙️ SPEAKING" if res.state == "speech_active" else ("⏳ PAUSE" if res.state == "pause" else "👂 LISTENING")
            print(f"  {status_glyph} | Elapsed: {res.total_duration_s:.1f}s | Speech: {res.speech_duration_s:.1f}s", end="\r", flush=True)

            if res.end_detected:
                print(f"\n[✔] End-of-speech detected! (Detection Delay: {res.detection_delay_s:.2f}s)")
                break

    full_audio = np.concatenate(recorded_frames, axis=0).flatten()
    sf.write(output_wav, full_audio, samplerate)
    return True

def main():
    print("=" * 80)
    print("REAL VOICE HUMAN BENCHMARK (Clean English vs Grammar Mistakes vs Hinglish)")
    print("Status: [NEEDS HUMAN] - User reads 3 Clean, 3 Grammar, and 3 Hinglish sentences.")
    print("Recordings & references are saved to data/fixtures_voice/ for automated regression.")
    print("=" * 80)

    for idx, item in enumerate(TEST_SUITE, start=1):
        print(f"\n{'='*80}")
        print(f"PROMPT {idx}/9: [{item['category']}] Sentence {item['sentence_num']}")
        print(f"{'='*80}")
        print(f"\nTarget Text to read aloud:\n\"{item['text']}\"\n")
        
        try:
            input("Press [ENTER] when ready to speak...")
        except EOFError:
            print("\n[Non-interactive environment detected] Exiting benchmark.")
            return

        wav_name = f"{item['id']}.wav"
        ref_name = f"{item['id']}.ref.txt"
        wav_path = os.path.join(FIXTURES_VOICE_DIR, wav_name)
        ref_path = os.path.join(FIXTURES_VOICE_DIR, ref_name)

        # Save reference text
        with open(ref_path, "w", encoding="utf-8") as f:
            f.write(item["text"].strip())

        record_audio_with_vad(wav_path, max_duration=15)

        # Transcribe with Whisper
        stt_res = stt_adapter.transcribe(wav_path, language=item["lang_code"])
        transcript = (stt_res.transcript or "").strip()

        # Compute WER
        wer_res = compute_wer(item["text"], transcript)

        print("\n" + "-" * 60)
        print("TRANSCRIPTION & WORD ERROR RATE (WER):")
        print(f"  Target:     \"{item['text']}\"")
        print(f"  Heard:      \"{transcript}\"")
        print(f"  Language:   {stt_res.language} (Script: {stt_res.script})")
        print(f"  Latency:    {stt_res.latency_ms:.1f}ms")
        print(f"  WER:        {wer_res['wer_percent']}% (Sub: {wer_res['substitutions']}, Del: {wer_res['deletions']}, Ins: {wer_res['insertions']})")
        print("-" * 60)

    print("\n" + "=" * 80)
    print("All 9 audio fixtures and reference files saved successfully in:", FIXTURES_VOICE_DIR)
    print("=" * 80)

if __name__ == "__main__":
    main()
