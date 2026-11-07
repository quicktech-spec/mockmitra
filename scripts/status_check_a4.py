import sys, os
sys.path.insert(0, os.path.abspath("."))
import re
import json
from fastapi.testclient import TestClient
from backend.server import app
from backend.config import load_settings

print("=== PART A4: CONFIG TRUTH ===")

# 1. Print config.yaml (masked)
print("--- config.yaml (keys masked) ---")
with open("config.yaml", "r", encoding="utf-8") as f:
    lines = f.readlines()
for line in lines:
    masked = re.sub(r"(gsk_[A-Za-z0-9_\-]{8})[A-Za-z0-9_\-]+", r"\1...", line)
    masked = re.sub(r"(AIza[A-Za-z0-9_\-]{8})[A-Za-z0-9_\-]+", r"\1...", masked)
    print(masked.rstrip())

# 2. Key config settings
settings = load_settings()
print("\n--- Key Settings Truth ---")
print(f"TTS Engine default: {settings.tts_engine}")
print(f"TTS Voice default: {settings.tts_voice}")
print(f"STT Model / Provider default: {settings.stt_model}")
print(f"vad.end_of_speech_silence_s: {settings.end_of_speech_silence_s}s")
print(f"vad.speculative_start_s: {settings.speculative_start_s}s")

# 3. Routing block
print("\n--- Routing Block ---")
print(json.dumps(settings.routing, indent=2))

# 4. Per-model limiter budgets
print("\n--- Per-Model Limiter Budgets ---")
from backend.llm.rate_limiter import get_rate_limiter
limiter = get_rate_limiter(settings)
print(json.dumps(limiter.get_all_daily_budgets(), indent=2))

# 5. GET /health output (via FastAPI TestClient)
print("\n--- GET /health Output ---")
client = TestClient(app)
resp = client.get("/health")
print(f"HTTP Status: {resp.status_code}")
health_data = resp.json()
print(json.dumps(health_data, indent=2))
