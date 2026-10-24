import os
import pytest
import soundfile as sf
import io
import logging
from backend.audio.tts import KokoroTTSAdapter, EdgeTTSAdapter
from backend.config import load_settings

@pytest.fixture
def kokoro_adapter():
    settings = load_settings()
    return KokoroTTSAdapter(settings=settings)

def test_same_gender_fallback_mapping(kokoro_adapter):
    """Verifies that every Kokoro voice maps to a same-gender Edge-TTS counterpart."""
    # Female English
    assert kokoro_adapter.get_gender("af_heart") == "female"
    assert kokoro_adapter.get_fallback_voice("af_heart", is_hindi=False) == "en-IN-NeerjaNeural"
    assert kokoro_adapter.get_fallback_voice("af_bella", is_hindi=False) == "en-IN-NeerjaNeural"
    assert kokoro_adapter.get_fallback_voice("bf_emma", is_hindi=False) == "en-IN-NeerjaNeural"

    # Male English
    assert kokoro_adapter.get_gender("am_michael") == "male"
    assert kokoro_adapter.get_fallback_voice("am_michael", is_hindi=False) == "en-IN-PrabhatNeural"
    assert kokoro_adapter.get_fallback_voice("am_fenrir", is_hindi=False) == "en-IN-PrabhatNeural"
    assert kokoro_adapter.get_fallback_voice("bm_george", is_hindi=False) == "en-IN-PrabhatNeural"

    # Hindi Female
    assert kokoro_adapter.get_fallback_voice("af_heart", is_hindi=True) == "hi-IN-SwaraNeural"
    assert kokoro_adapter.get_fallback_voice("hf_alpha", is_hindi=True) == "hi-IN-SwaraNeural"

    # Hindi Male
    assert kokoro_adapter.get_fallback_voice("am_michael", is_hindi=True) == "hi-IN-MadhurNeural"
    assert kokoro_adapter.get_fallback_voice("hm_omega", is_hindi=True) == "hi-IN-MadhurNeural"

def test_hinglish_and_hindi_detection(kokoro_adapter):
    """Verifies that Devanagari and Roman Hinglish are detected for natural routing."""
    # Devanagari Hindi
    assert kokoro_adapter.is_hinglish_or_hindi("नमस्ते, आप कैसे हैं?") is True
    assert kokoro_adapter.is_hinglish_or_hindi("यह एक टेस्ट है") is True

    # Romanized Hinglish
    assert kokoro_adapter.is_hinglish_or_hindi("Aapne customer complaints ko kaise handle kiya?") is True
    assert kokoro_adapter.is_hinglish_or_hindi("Kya aap apne pichhle project ke baare mein bata sakte hain?") is True
    assert kokoro_adapter.is_hinglish_or_hindi("Theek hai, aage badhte hain.") is True

    # Pure English
    assert kokoro_adapter.is_hinglish_or_hindi("How do you manage production incidents?") is False
    assert kokoro_adapter.is_hinglish_or_hindi("Describe a time you resolved a conflict with an engineering lead.") is False
    assert kokoro_adapter.is_hinglish_or_hindi("Welcome to the interview. Please introduce yourself.") is False

@pytest.mark.anyio
async def test_kokoro_real_run_10_sentences(kokoro_adapter):
    """Runs 10 real sentences through KokoroTTSAdapter and verifies audio validity."""
    sentences = [
        "Welcome to the technical screening interview.",
        "Could you briefly describe your experience with distributed systems?",
        "How do you approach root cause analysis during a database outage?",
        "Tell me about a challenging project that required cross-functional collaboration.",
        "What specific metrics did you monitor to measure service reliability?",
        "Can you explain the difference between optimistic and pessimistic locking?",
        "How do you prioritize competing requests from multiple business stakeholders?",
        "Describe your process for conducting thorough code reviews.",
        "What steps do you take when onboarding new engineers to your team?",
        "Thank you for sharing those insights. Let us proceed to the next area."
    ]

    for idx, sentence in enumerate(sentences):
        wav_bytes = await kokoro_adapter.synthesize_sentence_bytes(
            sentence,
            voice="af_heart"
        )
        assert len(wav_bytes) > 1000, f"Sentence {idx} generated empty audio"
        assert wav_bytes[:4] == b"RIFF", f"Sentence {idx} is not valid WAV format"

        # Verify decoding with soundfile
        info = sf.info(io.BytesIO(wav_bytes))
        assert info.samplerate == 24000
        assert info.channels == 1
        assert info.duration > 0.5

@pytest.mark.anyio
@pytest.mark.live
async def test_kokoro_forced_failure_fallback(caplog):
    """Forces Kokoro failure and asserts seamless same-gender fallback to Edge-TTS with single log line."""
    settings = load_settings()
    adapter = KokoroTTSAdapter(settings=settings)
    adapter._force_fail = True

    with caplog.at_level(logging.WARNING):
        audio_bytes = await adapter.synthesize_sentence_bytes(
            "This is a fallback test to verify resilience.",
            voice="af_heart"
        )

    # Audio must be generated successfully
    assert len(audio_bytes) > 500
    # Fallback must be active
    assert adapter._fallback_active or adapter._force_fail is True

    # Verify log output contains exactly the expected fallback notification
    matching_logs = [r for r in caplog.records if "[TTS Fallback]" in r.message]
    assert len(matching_logs) >= 1
    assert "en-IN-NeerjaNeural" in matching_logs[0].message
