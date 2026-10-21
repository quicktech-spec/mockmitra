import os
import sys
import asyncio
import numpy as np
import soundfile as sf
import av

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.audio.tts import EdgeTTSAdapter

FIXTURES_DIR = os.path.join(BASE_DIR, "data", "vad_fixtures")
os.makedirs(FIXTURES_DIR, exist_ok=True)

def mp3_to_wav_16k_mono(mp3_path: str, wav_path: str):
    """Converts any audio file to 16kHz mono 16-bit PCM WAV using PyAV."""
    container = av.open(mp3_path)
    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    frames = []
    for frame in container.decode(audio=0):
        frames.extend(resampler.resample(frame))
    
    out_container = av.open(wav_path, mode="w")
    out_stream = out_container.add_stream("pcm_s16le", rate=16000)
    out_stream.layout = "mono"
    for f in frames:
        for packet in out_stream.encode(f):
            out_container.mux(packet)
    for packet in out_stream.encode(None):
        out_container.mux(packet)
    out_container.close()
    container.close()

async def generate_fixtures():
    tts = EdgeTTSAdapter()
    
    # 1. Synthesize base speech clips
    temp_s1 = os.path.join(FIXTURES_DIR, "temp_s1.mp3")
    temp_s2 = os.path.join(FIXTURES_DIR, "temp_s2.mp3")
    temp_long = os.path.join(FIXTURES_DIR, "temp_long.mp3")

    await tts.synthesize("I have two years of experience as a software developer working with Python.", output_path=temp_s1)
    await tts.synthesize("We deployed our microservices onto AWS using Docker containers and Kubernetes.", output_path=temp_s2)
    long_text = (
        "During my previous role as a backend engineer, I was responsible for designing and maintaining our core payment API. "
        "We used FastAPI, Redis for caching session states, PostgreSQL as our primary relational database, and Apache Kafka for asynchronous event queues. "
        "When our transaction volumes increased during the holiday season, we scaled our application horizontally with Kubernetes pods."
    )
    await tts.synthesize(long_text, output_path=temp_long)

    wav_s1 = os.path.join(FIXTURES_DIR, "temp_s1.wav")
    wav_s2 = os.path.join(FIXTURES_DIR, "temp_s2.wav")
    wav_long = os.path.join(FIXTURES_DIR, "long_answer.wav")

    mp3_to_wav_16k_mono(temp_s1, wav_s1)
    mp3_to_wav_16k_mono(temp_s2, wav_s2)
    mp3_to_wav_16k_mono(temp_long, wav_long)

    d1, sr = sf.read(wav_s1, dtype="int16")
    d2, _ = sf.read(wav_s2, dtype="int16")

    # A. short_answer.wav: ~2.5s speech + 2.0s silence
    silence_2s = np.zeros(int(16000 * 2.0), dtype="int16")
    short_audio = np.concatenate([d1, silence_2s])
    sf.write(os.path.join(FIXTURES_DIR, "short_answer.wav"), short_audio, 16000)

    # B. pause_1_2s.wav: Speech 1 + 1.2s silence + Speech 2 + 2.0s silence
    silence_1_2s = np.zeros(int(16000 * 1.2), dtype="int16")
    pause_audio = np.concatenate([d1, silence_1_2s, d2, silence_2s])
    sf.write(os.path.join(FIXTURES_DIR, "pause_1_2s.wav"), pause_audio, 16000)

    # C. pause_2_5s.wav: Speech 1 + 2.5s silence
    silence_2_5s = np.zeros(int(16000 * 2.5), dtype="int16")
    pause_2_5_audio = np.concatenate([d1, silence_2_5s])
    sf.write(os.path.join(FIXTURES_DIR, "pause_2_5s.wav"), pause_2_5_audio, 16000)

    # D. room_noise.wav: 3.5s realistic ambient noise (low-amplitude brownian/gaussian noise)
    np.random.seed(42)
    ambient_noise = np.random.normal(0, 75, int(16000 * 3.5)).astype(np.int16)
    sf.write(os.path.join(FIXTURES_DIR, "room_noise.wav"), ambient_noise, 16000)

    # E. silence.wav: 3.5s pure digital silence
    pure_silence = np.zeros(int(16000 * 3.5), dtype="int16")
    sf.write(os.path.join(FIXTURES_DIR, "silence.wav"), pure_silence, 16000)

    # Cleanup temp files
    for f in [temp_s1, temp_s2, temp_long, wav_s1, wav_s2]:
        if os.path.exists(f):
            try:
                os.remove(f)
            except Exception:
                pass

    print("Successfully generated all VAD audio fixtures in:", FIXTURES_DIR)
    for item in os.listdir(FIXTURES_DIR):
        fpath = os.path.join(FIXTURES_DIR, item)
        if item.endswith(".wav"):
            inf = sf.info(fpath)
            print(f"  - {item:18s}: {inf.duration:.2f}s ({inf.samplerate}Hz, {inf.subtype})")

if __name__ == "__main__":
    asyncio.run(generate_fixtures())
