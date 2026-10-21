import os
import sys
import time
import numpy as np
import sounddevice as sd
import soundfile as sf

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

def record_sample(duration=5, samplerate=16000, output_path="data/mic_sample.wav"):
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    full_output_path = os.path.join(base_dir, output_path)
    os.makedirs(os.path.dirname(full_output_path), exist_ok=True)

    target_sentence = 'Tell me about a time you handled a difficult customer.'
    
    print("\n" + "=" * 60)
    print(">>> MICROPHONE CHECK & RECORDING <<<")
    print(f"Target sentence to read out loud:\n\"{target_sentence}\"")
    print("=" * 60)
    
    for i in range(3, 0, -1):
        print(f"Starting in {i}...")
        time.sleep(1)

    print("\n" + "*" * 60)
    print(f"[*** RECORDING NOW! READ OUT LOUD: \"{target_sentence}\" ***]")
    print("*" * 60 + "\n")

    recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='float32')
    sd.wait()

    print("[OK] Recording finished! Processing audio levels...")

    audio = recording.flatten()
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio ** 2)))
    
    peak_db = 20 * np.log10(peak) if peak > 1e-7 else -100.0
    rms_db = 20 * np.log10(rms) if rms > 1e-7 else -100.0

    sf.write(full_output_path, audio, samplerate)
    
    print("-" * 40)
    print(f"Saved audio:    {full_output_path}")
    print(f"Duration:       {duration} seconds")
    print(f"Peak level:     {peak:.4f} ({peak_db:.1f} dBFS)")
    print(f"Average (RMS):  {rms:.4f} ({rms_db:.1f} dBFS)")
    
    if peak < 0.03:
        print("Status:         [LOW INPUT LEVEL] Audio may be too quiet.")
    else:
        print("Status:         [HEALTHY LEVEL] Audio level is clear and sufficient.")
    print("-" * 40)
    return full_output_path, peak, rms

if __name__ == "__main__":
    record_sample()
