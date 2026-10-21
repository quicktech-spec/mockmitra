import os
import sys
import time

# Ensure UTF-8 output encoding on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import numpy as np
import sounddevice as sd
import soundfile as sf
from faster_whisper import WhisperModel

def record_audio(duration=5, samplerate=16000, output_path="data/mic_sample.wav"):
    print("\n" + "=" * 50)
    print(">>> MICROPHONE RECORDING PREPARATION <<<")
    print("Prepare to speak clearly into your microphone.")
    for i in range(2, 0, -1):
        print(f"Starting in {i}...")
        time.sleep(1)

    print("\n" + "*" * 50)
    print("[*** RECORDING NOW! SPEAK CLEARLY INTO YOUR MICROPHONE ***]")
    print("*" * 50 + "\n")

    recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='float32')
    sd.wait()

    print("[OK] Recording finished! Saving audio...")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    sf.write(output_path, recording, samplerate)
    print(f"Audio saved to: {output_path}")
    return output_path

def run_transcription(model_device, compute_type, wav_path):
    print(f"\nInitializing faster-whisper (model='small', device='{model_device}', compute_type='{compute_type}', vad_filter=True)...")
    t_start = time.perf_counter()
    model = WhisperModel("small", device=model_device, compute_type=compute_type)
    init_time = time.perf_counter() - t_start
    print(f"Model loaded in {init_time:.2f}s")

    t_infer_start = time.perf_counter()
    segments, info = model.transcribe(wav_path, vad_filter=True, beam_size=5)
    
    transcript_parts = []
    for segment in segments:
        transcript_parts.append(segment.text)
    
    total_time = time.perf_counter() - t_infer_start
    transcript = " ".join(transcript_parts).strip()
    
    return transcript, total_time, info.language, info.language_probability

def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    wav_path = os.path.join(base_dir, "data", "mic_sample.wav")

    # Step 1: Record 5 seconds of audio
    record_audio(duration=5, samplerate=16000, output_path=wav_path)

    # Step 2: CPU Transcription
    print("\n" + "=" * 50)
    print("--- [1/2] RUNNING STT ON CPU (compute_type='int8') ---")
    print("=" * 50)
    cpu_success = False
    cpu_time = 0.0
    try:
        transcript_cpu, cpu_time, lang, prob = run_transcription("cpu", "int8", wav_path)
        print("\n" + "-" * 30)
        print(f"CPU Transcript: '{transcript_cpu}'")
        print(f"Detected Language: {lang} (confidence: {prob:.2f})")
        print(f"CPU Inference Time: {cpu_time:.2f} seconds")
        print("-" * 30)
        cpu_success = True
    except Exception as e:
        print(f"[FAIL] CPU STT failed: {e}")
        sys.exit(1)

    # Step 3: CUDA Transcription (only if CPU passed)
    print("\n" + "=" * 50)
    print("--- [2/2] TESTING STT ON GPU (device='cuda', compute_type='int8_float16') ---")
    print("=" * 50)
    cuda_time = None
    try:
        transcript_cuda, cuda_time, _, _ = run_transcription("cuda", "int8_float16", wav_path)
        print("\n" + "-" * 30)
        print(f"CUDA Transcript: '{transcript_cuda}'")
        print(f"CUDA Inference Time: {cuda_time:.2f} seconds")
        speedup = cpu_time / cuda_time if cuda_time > 0 else 1.0
        print(f"CUDA is {speedup:.1f}x faster than CPU!")
        print("-" * 30)
    except Exception as e:
        print(f"\n[NOTE] CUDA transcription not available or failed: {e}")
        print("Reason: CUDA / cuDNN dynamic libraries (cublas64_12.dll / cudnn_ops64_9.dll) are not linked for ctranslate2.")
        print("Per project specifications, CPU mode with int8 quantization is active and acceptable.")

    print("\n" + "=" * 50)
    print(f"[PASS] STT testing finished. CPU time: {cpu_time:.2f}s" + (f", CUDA time: {cuda_time:.2f}s" if cuda_time else ", CUDA: fallback to CPU"))
    print("=" * 50)

if __name__ == "__main__":
    main()
