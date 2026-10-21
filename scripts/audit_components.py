import os
import sys
import time
import asyncio
import numpy as np
import soundfile as sf

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings, Settings
from backend.llm.client import MultiProviderLLMClient
from backend.audio.stt import GroqSTTAdapter
from backend.audio.tts import EdgeTTSAdapter

def audit_llm_and_reasoning():
    settings = load_settings()
    client = MultiProviderLLMClient(settings=settings)

    print("=" * 60)
    print("AUDIT: LLM PROVIDERS INDIVIDUALLY")
    print("=" * 60)

    # 1. Primary Groq
    t0 = time.perf_counter()
    resp_primary = client._call_groq(settings.live_chat_model, [{"role": "user", "content": "Say 'Primary Groq is online'"}])
    t_primary = time.perf_counter() - t0
    print(f"PRIMARY_GROQ ({settings.live_chat_model}):\nTime: {t_primary:.3f}s\nOutput: {resp_primary.strip()[:100]}")

    # 2. Secondary Groq
    t0 = time.perf_counter()
    resp_secondary = client._call_groq(settings.fallback_chat_model, [{"role": "user", "content": "Say 'Secondary Groq is online'"}])
    t_secondary = time.perf_counter() - t0
    print(f"\nSECONDARY_GROQ ({settings.fallback_chat_model}):\nTime: {t_secondary:.3f}s\nOutput: {resp_secondary.strip()[:100]}")

    # 3. Gemini
    t0 = time.perf_counter()
    resp_gemini = client._call_gemini(settings.gemini_fallback_model, "Say 'Google Gemini is online'")
    t_gemini = time.perf_counter() - t0
    print(f"\nGEMINI ({settings.gemini_fallback_model}):\nTime: {t_gemini:.3f}s\nOutput: {resp_gemini.strip()[:100]}")

    # 4. Fallback chain with bad primary
    print("\n" + "=" * 60)
    print("AUDIT: FALLBACK CHAIN (FORCING PRIMARY TO FAIL)")
    print("=" * 60)
    broken_settings = Settings(
        groq_api_key=settings.groq_api_key,
        gemini_api_key=settings.gemini_api_key,
        live_chat_model="invalid-groq-model-xyz",
        fallback_chat_model=settings.fallback_chat_model,
        gemini_fallback_model=settings.gemini_fallback_model,
        evaluation_model=settings.evaluation_model,
        stt_model=settings.stt_model,
        tts_voice_en=settings.tts_voice_en,
        tts_voice_hi=settings.tts_voice_hi
    )
    fallback_client = MultiProviderLLMClient(settings=broken_settings)
    t0 = time.perf_counter()
    fallback_resp = fallback_client.generate([{"role": "user", "content": "Say 'Fallback successfully answered'"}])
    t_fallback = time.perf_counter() - t0
    print(f"FALLBACK_TRIGGERED:\nProvider: {fallback_resp.provider}\nModel: {fallback_resp.model}\nTime: {t_fallback:.3f}s\nOutput: {fallback_resp.content.strip()[:100]}")

    # 5. Reasoning Leak Test
    print("\n" + "=" * 60)
    print("AUDIT: REASONING LEAK TEST")
    print("=" * 60)
    puzzle = "A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the ball cost? Think step by step and answer."
    t0 = time.perf_counter()
    reasoning_resp = client.generate([{"role": "user", "content": puzzle}])
    t_reasoning = time.perf_counter() - t0
    contains_think_tag = "<think>" in reasoning_resp.content or "</think>" in reasoning_resp.content
    print(f"REASONING_LEAK_CHECK:\nContains <think> tag: {contains_think_tag}\nLatency: {t_reasoning:.3f}s\nOutput: {reasoning_resp.content.strip()[:150]}")

def audit_stt():
    settings = load_settings()
    stt = GroqSTTAdapter(settings=settings)

    print("\n" + "=" * 60)
    print("AUDIT: SPEECH-TO-TEXT (REAL VS SILENCE)")
    print("=" * 60)

    # 1. Real sample
    sample_path = os.path.join(project_root, "data", "mic_sample.wav")
    if os.path.exists(sample_path):
        res_real = stt.transcribe(sample_path)
        print(f"STT_REAL_SAMPLE:\nTranscript: {res_real.transcript}\nDetected Speech: {res_real.is_speech_detected}\nLatency: {res_real.latency_ms:.1f}ms\nAPI Time: {res_real.api_time_s:.3f}s")
    else:
        print(f"STT_REAL_SAMPLE: File not found at {sample_path}")

    # 2. Silent audio file
    silent_path = os.path.join(project_root, "data", "audit_silent.wav")
    sr = 16000
    silent_data = np.zeros(sr * 2, dtype=np.float32)
    sf.write(silent_path, silent_data, sr)

    res_silent = stt.transcribe(silent_path)
    print(f"\nSTT_SILENT_SAMPLE:\nTranscript: '{res_silent.transcript}'\nDetected Speech: {res_silent.is_speech_detected}\nError: {res_silent.error}\nLatency: {res_silent.latency_ms:.1f}ms")

async def audit_tts():
    settings = load_settings()
    tts = EdgeTTSAdapter(settings=settings)

    print("\n" + "=" * 60)
    print("AUDIT: TEXT-TO-SPEECH (EN & HI)")
    print("=" * 60)

    out_en = os.path.join(project_root, "data", "audit_tts_en.mp3")
    out_hi = os.path.join(project_root, "data", "audit_tts_hi.mp3")

    # English
    t0 = time.perf_counter()
    await tts.synthesize("Welcome to your interview. Let us begin.", voice=settings.tts_voice_en, output_path=out_en)
    t_en = time.perf_counter() - t0
    size_en = os.path.getsize(out_en) if os.path.exists(out_en) else 0
    print(f"TTS_ENGLISH ({settings.tts_voice_en}):\nTime: {t_en:.3f}s\nFile Size: {size_en} bytes\nPath: {out_en}")

    # Hindi
    t0 = time.perf_counter()
    await tts.synthesize("Aapka interview session shuru ho raha hai.", voice=settings.tts_voice_hi, output_path=out_hi)
    t_hi = time.perf_counter() - t0
    size_hi = os.path.getsize(out_hi) if os.path.exists(out_hi) else 0
    print(f"\nTTS_HINDI ({settings.tts_voice_hi}):\nTime: {t_hi:.3f}s\nFile Size: {size_hi} bytes\nPath: {out_hi}")

if __name__ == "__main__":
    audit_llm_and_reasoning()
    audit_stt()
    asyncio.run(audit_tts())
