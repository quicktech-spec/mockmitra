"""
tests/test_voice_engine_config.py

Tests for Prompt X2: Voice engine selection, safety fallback, and configuration:
- Config validation: tts.engine in {kokoro, edge}, tts.style_preset in {neutral, warm}
- Default config selects Kokoro af_heart and neutral preset
- Fallback when Edge-TTS times out or raises error => falls back to Kokoro audio
- Ack cache invalidation on engine or voice change
- Start message with an invalid voice => safe fallback to default voice
- Tracer logging on fallback and success
"""

import os
import subprocess
import pytest
import asyncio
from pydantic import ValidationError
from backend.config import Settings, load_settings
from backend.audio.tts import EdgeTTSAdapter, KokoroTTSAdapter, get_tts_adapter
from backend.audio.acknowledgements import (
    AcknowledgementManager,
    invalidate_ack_cache,
    _SHARED_ACK_AUDIO_CACHE
)
from backend.ws_handler import InterviewWebSocketHandler

# 1. Config Validation Tests

def test_default_config_selects_kokoro_af_heart():
    """Asserts that default configuration strictly pins Kokoro af_heart and neutral preset."""
    settings = load_settings()
    assert settings.tts_engine == "kokoro", f"Default tts_engine must be 'kokoro', got '{settings.tts_engine}'"
    assert settings.tts_voice == "af_heart", f"Default tts_voice must be 'af_heart', got '{settings.tts_voice}'"
    assert settings.tts_style_preset == "neutral", f"Default tts_style_preset must be 'neutral', got '{settings.tts_style_preset}'"

def test_valid_tts_engine_and_style_preset():
    """Verifies that valid engine and style_preset values parse correctly."""
    s_kokoro_warm = Settings(groq_api_key="mock-key", tts_engine="kokoro", tts_style_preset="warm")
    assert s_kokoro_warm.tts_engine == "kokoro"
    assert s_kokoro_warm.tts_style_preset == "warm"

    s_edge_neutral = Settings(groq_api_key="mock-key", tts_engine="edge", tts_style_preset="neutral")
    assert s_edge_neutral.tts_engine == "edge"
    assert s_edge_neutral.tts_style_preset == "neutral"

def test_invalid_tts_engine_raises_validation_error():
    """Verifies that invalid tts_engine raises a ValueError / ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(groq_api_key="mock-key", tts_engine="invalid_engine_name")
    assert "tts_engine must be either 'kokoro' or 'edge'" in str(exc_info.value)

def test_invalid_tts_style_preset_raises_validation_error():
    """Verifies that invalid tts_style_preset raises a ValueError / ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(groq_api_key="mock-key", tts_style_preset="hyper_energetic")
    assert "tts_style_preset must be either 'neutral' or 'warm'" in str(exc_info.value)

# 2. Adapter Factory Test

def test_get_tts_adapter_factory():
    """Verifies factory returns EdgeTTSAdapter or KokoroTTSAdapter based on engine parameter or settings."""
    s_kokoro = Settings(groq_api_key="mock-key", tts_engine="kokoro")
    ad_kokoro = get_tts_adapter(s_kokoro)
    assert isinstance(ad_kokoro, KokoroTTSAdapter)

    s_edge = Settings(groq_api_key="mock-key", tts_engine="edge")
    ad_edge = get_tts_adapter(s_edge)
    assert isinstance(ad_edge, EdgeTTSAdapter)

    # Explicit engine override
    ad_override = get_tts_adapter(s_kokoro, engine="edge")
    assert isinstance(ad_override, EdgeTTSAdapter)

# 3. Fallback when Edge Engine Times Out or Raises

class MockTracer:
    def __init__(self):
        self.events = []

    def log_event(self, event_type: str, data: dict):
        self.events.append({"event": event_type, "data": data})

@pytest.mark.anyio
async def test_edge_fallback_on_timeout():
    """Verifies that when Edge TTS times out, it falls back to Kokoro and returns audio."""
    settings = load_settings()
    edge_adapter = EdgeTTSAdapter(settings=settings)
    edge_adapter._force_timeout = True
    tracer = MockTracer()

    wav_bytes = await edge_adapter.synthesize_sentence_bytes(
        "This is an automated safety fallback test.",
        voice="en-IN-NeerjaNeural",
        tracer=tracer
    )

    assert wav_bytes is not None and len(wav_bytes) > 0, "Fallback must return non-empty PCM WAV audio"
    assert wav_bytes.startswith(b"RIFF"), "Output audio must be valid WAV format"

    # Check tracer event
    fallback_events = [e for e in tracer.events if e["event"] == "TTS_SYNTHESIS" and e["data"].get("fallback") is True]
    assert len(fallback_events) >= 1, "Tracer must record TTS_SYNTHESIS fallback event"
    assert fallback_events[0]["data"]["fallback_engine"] == "kokoro"

@pytest.mark.anyio
async def test_edge_fallback_on_error():
    """Verifies that when Edge TTS raises an exception, it falls back to Kokoro."""
    settings = load_settings()
    edge_adapter = EdgeTTSAdapter(settings=settings)
    edge_adapter._force_fail = True
    tracer = MockTracer()

    wav_bytes = await edge_adapter.synthesize_sentence_bytes(
        "Another sentence ensuring candidate never hears silence.",
        voice="en-IN-PrabhatNeural",
        tracer=tracer
    )

    assert wav_bytes is not None and len(wav_bytes) > 0
    assert wav_bytes.startswith(b"RIFF")

    fallback_events = [e for e in tracer.events if e["event"] == "TTS_SYNTHESIS" and e["data"].get("fallback") is True]
    assert len(fallback_events) >= 1
    assert fallback_events[0]["data"]["fallback_engine"] == "kokoro"

# 4. Ack Cache Invalidation Tests

def test_ack_cache_invalidation():
    """Verifies cache keys are correctly populated and invalidated on engine/voice change."""
    global _SHARED_ACK_AUDIO_CACHE
    mgr = AcknowledgementManager()

    # Seed mock cache data
    _SHARED_ACK_AUDIO_CACHE[("edge", "en-IN-NeerjaNeural", "Mm-hm.")] = b"mock_edge_neerja_ack"
    _SHARED_ACK_AUDIO_CACHE[("edge", "en-IN-PrabhatNeural", "Mm-hm.")] = b"mock_edge_prabhat_ack"
    _SHARED_ACK_AUDIO_CACHE[("kokoro", "af_heart", "Mm-hm.")] = b"mock_kokoro_heart_ack"
    _SHARED_ACK_AUDIO_CACHE[("en-IN-NeerjaNeural", "Mm-hm.")] = b"mock_neerja_ack"

    assert mgr.get_audio("Mm-hm.", "en-IN-NeerjaNeural", engine="edge") == b"mock_edge_neerja_ack"
    assert mgr.get_audio("Mm-hm.", "af_heart", engine="kokoro") == b"mock_kokoro_heart_ack"

    # Invalidate edge engine only
    invalidate_ack_cache(engine="edge")
    assert mgr.get_audio("Mm-hm.", "en-IN-NeerjaNeural", engine="edge") is None
    # Kokoro remains cached
    assert mgr.get_audio("Mm-hm.", "af_heart", engine="kokoro") == b"mock_kokoro_heart_ack"

    # Invalidate all
    invalidate_ack_cache()
    assert len(_SHARED_ACK_AUDIO_CACHE) == 0

# 5. Start Message Voice Selection & Safe Fallback Tests

class MockWebSocket:
    def __init__(self):
        self.sent_messages = []
        self.client_state = type("State", (), {"name": "CONNECTED"})()

    async def send_text(self, text: str):
        self.sent_messages.append(text)

@pytest.mark.anyio
async def test_start_session_with_invalid_voice_falls_back_to_default():
    """Verifies that start message with an invalid/unknown voice safely falls back to default voice."""
    settings = load_settings()
    ws = MockWebSocket()
    handler = InterviewWebSocketHandler(websocket=ws, session_id="test_session_fallback", settings=settings)

    payload = {
        "consent": True,
        "voice": "non_existent_fake_voice_12345",
        "role": "Customer Support",
        "difficulty": "adaptive"
    }

    await handler.handle_start_session(payload)
    # Default voice must be used
    assert handler.session_voice == settings.tts_voice
    assert handler.session_voice == "af_heart"
    assert handler.session_engine == "kokoro"

@pytest.mark.anyio
async def test_start_session_with_valid_edge_voice_selects_edge_engine():
    """Verifies that requesting a valid Edge voice sets session_voice and configures engine to edge."""
    settings = load_settings()
    ws = MockWebSocket()
    handler = InterviewWebSocketHandler(websocket=ws, session_id="test_session_edge", settings=settings)

    payload = {
        "consent": True,
        "voice": "en-IN-NeerjaNeural",
        "role": "Software Developer",
        "difficulty": "medium"
    }

    await handler.handle_start_session(payload)
    assert handler.session_voice == "en-IN-NeerjaNeural"
    assert handler.session_engine == "edge"
    assert isinstance(handler.tts_manager.adapter, EdgeTTSAdapter)

# 6. UI Playwright Test with Fake Backend

def test_voice_picker_ui_playwright():
    """Runs real Playwright browser test verifying voice picker dropdown, localStorage, and preview endpoint."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script_path = os.path.join(repo_root, "frontend", "scripts", "test_voice_picker.mjs")
    res = subprocess.run(
        ["node", script_path],
        cwd=os.path.join(repo_root, "frontend"),
        capture_output=True,
        text=True,
        timeout=30
    )
    assert res.returncode == 0, f"Playwright UI test failed with exit code {res.returncode}: {res.stderr}"
    assert "[PASS] Voice Picker UI and preview interactions verified successfully!" in res.stdout
