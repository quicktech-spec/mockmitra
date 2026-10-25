import os
import sys
import pytest
from unittest.mock import MagicMock, patch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.audio.stt import GroqSTTAdapter, STTResult, contains_devanagari
from scripts.wer import compute_wer, normalize_text_for_wer

def test_wer_calculation_two_handmade_examples():
    """Verify WER computation on 2 known hand-made examples."""
    # Example 1: 1 word substitution out of 11 words
    ref1 = "I use Docker to containerize our microservices and deploy via Kubernetes"
    hyp1 = "I use Docker to containerize our microservices and deploy using Kubernetes"
    res1 = compute_wer(ref1, hyp1)

    assert res1["ref_words_count"] == 11
    assert res1["substitutions"] == 1
    assert res1["deletions"] == 0
    assert res1["insertions"] == 0
    assert res1["hits"] == 10
    assert abs(res1["wer"] - (1.0 / 11.0)) < 0.001
    assert abs(res1["wer_percent"] - 9.09) < 0.1

    # Example 2: 2 word insertions out of 8 words
    ref2 = "Main client side pe exponential backoff implement karunga"
    hyp2 = "Main client side pe exponential backoff with jitter implement karunga"
    res2 = compute_wer(ref2, hyp2)

    assert res2["ref_words_count"] == 8
    assert res2["insertions"] == 2
    assert res2["substitutions"] == 0
    assert res2["deletions"] == 0
    assert res2["hits"] == 8
    assert abs(res2["wer"] - (2.0 / 8.0)) < 0.001
    assert abs(res2["wer_percent"] - 25.0) < 0.1

def test_contains_devanagari():
    """Verify Devanagari Unicode detection."""
    assert not contains_devanagari("I am a software engineer")
    assert not contains_devanagari("Main client side pe Redis use karta hu")
    assert contains_devanagari("नमस्ते दुनिया")
    assert contains_devanagari("मैं एक सॉफ्टवेयर इंजीनियर हूँ")

def test_stt_prompt_conditioning_and_language_recording():
    """Verify prompt conditioning and language parameters in GroqSTTAdapter."""
    adapter = GroqSTTAdapter()
    
    # Mock groq client
    mock_resp = MagicMock()
    mock_resp.text = "I have two years experience with Python."
    mock_resp.language = "english"
    
    mock_create = MagicMock(return_value=mock_resp)
    adapter._groq_client = MagicMock()
    adapter._groq_client.audio.transcriptions.create = mock_create

    import numpy as np
    dummy_audio = (np.random.normal(0, 0.2, 16000 * 2)).astype(np.float32)

    # 1. English invocation
    res_en = adapter.transcribe(dummy_audio, language="en")
    assert res_en.is_speech_detected
    assert res_en.requested_language == "en"
    assert res_en.language == "english"
    assert res_en.script == "latin"
    
    call_kwargs_en = mock_create.call_args[1]
    assert call_kwargs_en["language"] == "en"
    assert "FastAPI" in call_kwargs_en["prompt"]

    # 2. Hinglish Roman invocation
    mock_resp.text = "Maine FastAPI use kiya tha."
    mock_resp.language = "hindi"
    res_hi = adapter.transcribe(dummy_audio, language="hi", prefer_roman_hinglish=True)
    assert res_hi.requested_language == "hi"
    assert res_hi.script == "latin"

    call_kwargs_hi = mock_create.call_args[1]
    assert "Hinglish interview conversation" in call_kwargs_hi["prompt"]

@pytest.mark.live
def test_stt_retry_on_api_error_exponential_backoff():
    """Verify adapter retries up to 3 times on transient API errors."""
    adapter = GroqSTTAdapter()
    
    mock_create = MagicMock(side_effect=[
        Exception("503 Service Unavailable"),
        Exception("429 Rate Limit Exceeded"),
        MagicMock(text="Third attempt success", language="english")
    ])
    adapter._groq_client = MagicMock()
    adapter._groq_client.audio.transcriptions.create = mock_create

    import numpy as np
    dummy_audio = (np.random.normal(0, 0.2, 16000 * 2)).astype(np.float32)

    with patch("time.sleep", return_value=None):
        res = adapter.transcribe(dummy_audio, language="en")

    assert res.is_speech_detected
    assert res.transcript == "Third attempt success"
    assert res.retries_count == 2
    assert mock_create.call_count == 3
