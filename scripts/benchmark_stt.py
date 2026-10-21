import os
import sys
import time
from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()

def benchmark_local_models(wav_path):
    from faster_whisper import WhisperModel

    models = ["tiny", "base", "small"]
    results = []

    print("\n" + "=" * 60)
    print(">>> 2. LOCAL FASTER-WHISPER BENCHMARK (CPU, int8, vad_filter=True) <<<")
    print("=" * 60)

    for m in models:
        print(f"\n--- Model: '{m}' ---")
        print(f"Loading faster-whisper '{m}' on CPU...")
        t_load_start = time.perf_counter()
        model = WhisperModel(m, device="cpu", compute_type="int8")
        load_time = time.perf_counter() - t_load_start
        print(f"Model '{m}' load time: {load_time:.2f}s")

        print(f"Transcribing '{wav_path}' with vad_filter=True...")
        t_trans_start = time.perf_counter()
        segments, info = model.transcribe(wav_path, vad_filter=True, beam_size=5)
        transcript = " ".join(s.text for s in segments).strip()
        trans_time = time.perf_counter() - t_trans_start

        print(f"Transcription time:  {trans_time:.2f}s")
        print(f"Detected language:   {info.language} ({info.language_probability:.2f})")
        print(f"Transcript:          \"{transcript}\"")

        results.append({
            "model": f"faster-whisper ({m})",
            "type": "Local CPU (int8)",
            "load_time": f"{load_time:.2f}s",
            "trans_time": f"{trans_time:.2f}s",
            "transcript": transcript
        })

    return results

def benchmark_groq_stt(wav_path):
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if not groq_key:
        print("\n[Groq STT] Error: GROQ_API_KEY is missing from .env")
        return None

    print("\n" + "=" * 60)
    print(">>> 3. CLOUD STT BENCHMARK (Groq Whisper) <<<")
    print("=" * 60)

    try:
        from groq import Groq
        client = Groq(api_key=groq_key)

        target_model = "whisper-large-v3-turbo"
        print(f"Attempting cloud transcription with model '{target_model}'...")

        t_start = time.perf_counter()
        try:
            with open(wav_path, "rb") as f:
                transcription = client.audio.transcriptions.create(
                    file=(os.path.basename(wav_path), f.read()),
                    model=target_model,
                    response_format="json"
                )
        except Exception as model_err:
            print(f"[Groq STT] Model '{target_model}' failed or not available: {model_err}")
            print("[Groq STT] Listing available models...")
            all_models = [m.id for m in client.models.list().data]
            whisper_models = [m for m in all_models if "whisper" in m.lower()]
            print(f"[Groq STT] Available whisper models: {whisper_models}")
            if whisper_models:
                target_model = whisper_models[0]
                print(f"[Groq STT] Retrying with closest model: '{target_model}'...")
                t_start = time.perf_counter()
                with open(wav_path, "rb") as f:
                    transcription = client.audio.transcriptions.create(
                        file=(os.path.basename(wav_path), f.read()),
                        model=target_model,
                        response_format="json"
                    )
            else:
                raise

        total_time = time.perf_counter() - t_start
        transcript_text = transcription.text.strip() if hasattr(transcription, "text") else str(transcription).strip()

        print(f"Model used:          {target_model}")
        print(f"Total time (call):   {total_time:.2f}s")
        print(f"Transcript:          \"{transcript_text}\"")

        return {
            "model": f"Groq ({target_model})",
            "type": "Cloud API",
            "load_time": "N/A (API)",
            "trans_time": f"{total_time:.2f}s",
            "transcript": transcript_text
        }
    except Exception as e:
        print(f"[Groq STT] Transcription failed: {e}")
        return None

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    wav_path = os.path.join(base_dir, "data", "mic_sample.wav")

    if not os.path.exists(wav_path):
        print(f"[Error] Audio file not found at: {wav_path}. Please run record_mic.py first.")
        sys.exit(1)

    local_results = benchmark_local_models(wav_path)
    cloud_result = benchmark_groq_stt(wav_path)

    all_results = local_results + ([cloud_result] if cloud_result else [])

    print("\n" + "=" * 70)
    print("STT BENCHMARK COMPARISON SUMMARY")
    print("=" * 70)
    print(f"{'Model':<25} | {'Load Time':<10} | {'Trans Time':<11} | {'Transcript'}")
    print("-" * 70)
    for r in all_results:
        print(f"{r['model']:<25} | {r['load_time']:<10} | {r['trans_time']:<11} | {r['transcript'][:35]}")
    print("=" * 70)

if __name__ == "__main__":
    main()
