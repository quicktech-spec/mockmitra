import os
import tempfile
import pytest
from backend.config import load_settings, Settings

def test_config_loads_values_from_env():
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".env") as f:
        f.write("GROQ_API_KEY=dummy-test-key-mock\n")
        f.write("LIVE_CHAT_MODEL=custom/model-name\n")
        f.write("TTS_VOICE_EN=custom-voice-en\n")
        f_path = f.name

    try:
        settings = load_settings(f_path)
        assert isinstance(settings, Settings)
        assert settings.groq_api_key == "dummy-test-key-mock"
        assert settings.live_chat_model == "custom/model-name"
        assert settings.tts_voice_en == "custom-voice-en"
        # Test defaults
        assert settings.fallback_chat_model == "openai/gpt-oss-20b"
        assert settings.stt_model == "whisper-large-v3-turbo"
    finally:
        if os.path.exists(f_path):
            os.remove(f_path)

def test_config_fails_clearly_if_key_missing():
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".env") as f:
        f.write("LIVE_CHAT_MODEL=custom/model-name\n") # GROQ_API_KEY omitted
        f_path = f.name

    try:
        with pytest.raises(ValueError) as exc_info:
            load_settings(f_path)
        assert "GROQ_API_KEY is missing or empty" in str(exc_info.value)
    finally:
        if os.path.exists(f_path):
            os.remove(f_path)
