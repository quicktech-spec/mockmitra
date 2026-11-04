import os
import re
import pytest
from fastapi.testclient import TestClient
from backend.server import app
from backend.llm.key_pool import KeyPool, KeySlot, reset_global_pools, _GLOBAL_POOLS

client = TestClient(app)

def test_health_endpoint_key_pool_telemetry():
    """
    Verifies that /health accurately exposes key pool telemetry:
      - loaded keys count
      - cooling keys count
      - same-org flags and slot names
      - ZERO secret key material in response body
    """
    reset_global_pools()

    groq_slots = [
        KeySlot("groq#1", "secret_groq_key_1"),
        KeySlot("groq#2", "secret_groq_key_2")
    ]
    groq_pool = KeyPool("groq", slots=groq_slots)
    # Mark groq#1 cooling with same-org detection
    groq_pool.mark_rate_limited("groq#1", retry_after_s=30.0, error_message="organization org_shared_abc TPD limit")
    groq_pool.mark_rate_limited("groq#2", retry_after_s=30.0, error_message="organization org_shared_abc TPD limit")

    gemini_slots = [
        KeySlot("gemini#1", "secret_gemini_key_1")
    ]
    gemini_pool = KeyPool("gemini", slots=gemini_slots)

    # Register into global pool table for testing with guaranteed teardown
    _GLOBAL_POOLS["groq"] = groq_pool
    _GLOBAL_POOLS["gemini"] = gemini_pool

    try:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()

        assert "key_pools" in data
        pools = data["key_pools"]

        # Groq pool telemetry
        assert pools["groq"]["keys_loaded"] == 2
        assert pools["groq"]["keys_cooling"] == 2
        assert pools["groq"]["has_shared_org"] is True
        assert pools["groq"]["shared_slots"] == ["groq#1", "groq#2"]

        # Gemini pool telemetry
        assert pools["gemini"]["keys_loaded"] == 1
        assert pools["gemini"]["keys_cooling"] == 0
        assert pools["gemini"]["has_shared_org"] is False

        # Assert ZERO secret key material is exposed in response JSON text
        resp_text = response.text
        assert "secret_groq_key_1" not in resp_text
        assert "secret_groq_key_2" not in resp_text
        assert "secret_gemini_key_1" not in resp_text
        assert "org_shared_abc" not in resp_text  # Raw org ID also not leaked
    finally:
        reset_global_pools()

def test_repo_has_no_api_key_patterns():
    """
    Grep-style security test asserting that the repository (excluding .env)
    contains zero string matching known key formats:
      - Groq API keys: gsk_[a-zA-Z0-9_-]{16,}
      - Gemini API keys: AIza[0-9A-Za-z_-]{20,}
    """
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    key_regex = re.compile(r"gsk_[a-zA-Z0-9_\-]{16,}|AIza[0-9A-Za-z_\-]{20,}")

    excluded_dirs = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
    leaked_files = []

    for dirpath, dirnames, filenames in os.walk(root_dir):
        # Prune excluded directories
        dirnames[:] = [d for d in dirnames if d not in excluded_dirs]

        for fname in filenames:
            # Skip .env and binary files
            if fname in (".env", ".env.local") or fname.endswith((".wav", ".mp3", ".onnx", ".db", ".png", ".jpg", ".pyc")):
                continue

            fpath = os.path.join(dirpath, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    matches = key_regex.findall(content)
                    if matches:
                        leaked_files.append((os.path.relpath(fpath, root_dir), matches))
            except Exception:
                pass

    assert len(leaked_files) == 0, f"Found API key patterns leaked in files: {leaked_files}"
