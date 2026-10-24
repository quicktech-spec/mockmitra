import sys
import time
import httpx
import pytest

@pytest.mark.live
def test_ollama():
    url = "http://127.0.0.1:11434/api/generate"
    model_name = "hermes3:3b"
    prompt = "Reply with the word OK."

    print(f"Connecting to local Ollama on {url}...")
    print(f"Sending prompt to model: {model_name}...")
    t0 = time.perf_counter()
    try:
        payload = {
            "model": model_name,
            "prompt": prompt,
            "stream": False
        }
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        latency_ms = (time.perf_counter() - t0) * 1000
        reply = data.get("response", "").strip()
        print("=" * 40)
        print(f"Provider: Local Ollama ({model_name})")
        print(f"Response: {reply}")
        print(f"Latency:  {latency_ms:.1f} ms")
        print("=" * 40)
        print("\n[PASS] Ollama test succeeded.")
        return True
    except Exception as e:
        print(f"[FAIL] Ollama test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_ollama()
    if not success:
        sys.exit(1)
