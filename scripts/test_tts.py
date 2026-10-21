import os
import sys
import time
import asyncio
import edge_tts

async def generate_speech(text: str, voice: str, output_path: str):
    print(f"Generating TTS with voice '{voice}'...")
    t0 = time.perf_counter()
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)
    elapsed = time.perf_counter() - t0
    file_size_kb = os.path.getsize(output_path) / 1024
    print(f"Saved: {output_path} ({file_size_kb:.1f} KB) in {elapsed:.2f}s")
    return elapsed

async def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)

    en_path = os.path.join(data_dir, "test_en_neerja.mp3")
    hi_path = os.path.join(data_dir, "test_hi_swara.mp3")

    en_text = "Hello! Welcome to your AI voice mock interview session. Let us begin."
    hi_text = "नमस्ते! आपके मॉक इंटरव्यू में आपका स्वागत है। चलिए शुरू करते हैं।"

    t1 = await generate_speech(en_text, "en-IN-NeerjaNeural", en_path)
    t2 = await generate_speech(hi_text, "hi-IN-SwaraNeural", hi_path)

    print("\nOpening audio files with your default media player...")
    try:
        os.startfile(en_path)
        await asyncio.sleep(1)
        os.startfile(hi_path)
    except Exception as e:
        print(f"Note: Could not launch media player: {e}")

    print("=" * 40)
    print(f"[PASS] TTS generation complete (English: {t1:.2f}s, Hindi: {t2:.2f}s)")
    print("=" * 40)

if __name__ == "__main__":
    asyncio.run(main())
