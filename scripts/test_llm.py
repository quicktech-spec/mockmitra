import os
import sys
import time
import pytest
from dotenv import load_dotenv

load_dotenv()

groq_key = os.getenv("GROQ_API_KEY", "").strip()
gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

@pytest.mark.live
def test_groq():
    if not groq_key:
        print("[Groq] No GROQ_API_KEY found in environment.")
        return False

    print("[Groq] Attempting call with model llama-3.3-70b-versatile...")
    try:
        from groq import Groq
        client = Groq(api_key=groq_key)
        
        target_model = "llama-3.3-70b-versatile"
        t0 = time.perf_counter()
        try:
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": "Reply with the word OK"}],
                model=target_model,
                max_tokens=10,
                temperature=0.0,
            )
        except Exception as model_err:
            print(f"[Groq] Model {target_model} error: {model_err}")
            print("[Groq] Checking available models...")
            models = [m.id for m in client.models.list().data]
            print(f"[Groq] Available models: {models[:5]}")
            # Find closest alternative
            target_model = next((m for m in models if "llama" in m and "versatile" in m), models[0])
            print(f"[Groq] Retrying with {target_model}...")
            t0 = time.perf_counter()
            chat_completion = client.chat.completions.create(
                messages=[{"role": "user", "content": "Reply with the word OK"}],
                model=target_model,
                max_tokens=10,
                temperature=0.0,
            )

        latency_ms = (time.perf_counter() - t0) * 1000
        reply = chat_completion.choices[0].message.content.strip()
        print("=" * 40)
        print(f"Provider: Groq ({target_model})")
        print(f"Response: {reply}")
        print(f"Latency:  {latency_ms:.1f} ms")
        print("=" * 40)
        return True
    except Exception as e:
        print(f"[Groq] Request failed: {e}")
        return False

@pytest.mark.live
def test_gemini():
    if not gemini_key:
        print("[Gemini] No GEMINI_API_KEY found in environment.")
        return False

    print("[Gemini] Attempting call with model gemini-3.5-flash-lite...")
    try:
        from google import genai
        client = genai.Client(api_key=gemini_key)
        
        target_model = "gemini-3.5-flash-lite"
        t0 = time.perf_counter()
        try:
            response = client.models.generate_content(
                model=target_model,
                contents="Reply with the word OK",
            )
        except Exception as model_err:
            print(f"[Gemini] Model {target_model} error: {model_err}")
            print("[Gemini] Checking available models...")
            models = [m.name for m in client.models.list()]
            print(f"[Gemini] Found {len(models)} models.")
            target_model = next((m for m in models if "flash" in m), models[0])
            print(f"[Gemini] Retrying with {target_model}...")
            t0 = time.perf_counter()
            response = client.models.generate_content(
                model=target_model,
                contents="Reply with the word OK",
            )

        latency_ms = (time.perf_counter() - t0) * 1000
        reply = response.text.strip()
        print("=" * 40)
        print(f"Provider: Google Gemini ({target_model})")
        print(f"Response: {reply}")
        print(f"Latency:  {latency_ms:.1f} ms")
        print("=" * 40)
        return True
    except Exception as e:
        print(f"[Gemini] Request failed: {e}")
        return False

if __name__ == "__main__":
    success = test_groq()
    if not success:
        print("\nGroq failed or key missing. Falling back to Google Gemini...")
        success = test_gemini()

    if not success:
        print("\n[FAIL] Both Groq and Gemini tests failed.")
        sys.exit(1)
    else:
        print("\n[PASS] LLM smoke test succeeded.")
