import pytest
import numpy as np
from unittest.mock import MagicMock
from backend.config import Settings
from backend.audio.stt import GroqSTTAdapter

@pytest.fixture
def mock_settings():
    return Settings(
        groq_api_key="mock-groq-key",
        stt_model="whisper-large-v3-turbo"
    )

def test_stt_silence_detection(mock_settings):
    adapter = GroqSTTAdapter(settings=mock_settings)
    adapter._groq_client = MagicMock()

    # Generate completely silent 1-second audio (zeros)
    silent_audio = np.zeros(16000, dtype=np.float32)

    result = adapter.transcribe(silent_audio, language="en")

    # Verify no API call was made
    adapter.groq_client.audio.transcriptions.create.assert_not_called()
    assert result.is_speech_detected is False
    assert result.transcript == ""
    assert "no speech detected" in result.error

def test_stt_empty_audio_detection(mock_settings):
    adapter = GroqSTTAdapter(settings=mock_settings)
    adapter._groq_client = MagicMock()

    empty_audio = np.array([], dtype=np.float32)
    result = adapter.transcribe(empty_audio)

    adapter.groq_client.audio.transcriptions.create.assert_not_called()
    assert result.is_speech_detected is False
    assert "no speech detected" in result.error
