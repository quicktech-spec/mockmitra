import time
import pytest
from unittest.mock import MagicMock, patch
from backend.llm.key_pool import KeyPool, KeySlot
from backend.llm.client import MultiProviderLLMClient, LLMResponse
from backend.audio.stt import GroqSTTAdapter, STTResult
from backend.interview.evaluator import PerAnswerEvaluator, PerAnswerEvaluation
from backend.interview.decision_engine import DecisionEngine
from backend.config import Settings

def build_test_settings():
    return Settings(
        groq_api_key="fake_groq_1",
        groq_api_key_2="fake_groq_2",
        gemini_api_key="fake_gemini_1",
        live_chat_model="qwen/qwen3.8-27b",
        fallback_chat_model="openai/gpt-oss-20b",
        gemini_fallback_model="gemini-3.5-flash-lite",
        per_answer_model="qwen/qwen3.8-27b",
        evaluation_model="openai/gpt-oss-120b",
        evaluator_thresholds={
            "qwen/qwen3.8-27b": {"t_low": 22.0, "t_high": 67.5, "status": "provisional"},
            "gemini-3.5-flash-lite": {"t_low": 29.4, "t_high": 65.2, "status": "calibrated"}
        }
    )

def test_429_on_key_1_then_success_on_key_2():
    """
    Simulates 429 on groq#1 followed by immediate success on groq#2.
    Asserts:
      - Model stays pinned (qwen/qwen3.8-27b)
      - Fallback flag is False
      - Key rotation occurred
    """
    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
    ]
    groq_pool = KeyPool(provider="groq", slots=slots)
    settings = build_test_settings()

    client = MultiProviderLLMClient(
        settings=settings,
        allow_long_backoff=False,
        max_backoff_s=1.0,
        groq_pool=groq_pool
    )

    # Mock Groq client calls: slot groq#1 throws 429, slot groq#2 returns valid response
    call_records = []

    def mock_create(*args, **kwargs):
        # Determine which client was called
        caller_slot = getattr(mock_create, "current_slot", "groq#1")
        call_records.append(caller_slot)
        if caller_slot == "groq#1":
            raise RuntimeError("Error code: 429 - Rate limit reached for model `qwen/qwen3.8-27b` (TPD limit)")
        # groq#2 succeeds
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content="Mocked answer from key 2"))]
        mock_resp.usage = MagicMock(prompt_tokens=15, completion_tokens=8)
        return mock_resp

    def mock_get_groq_client(slot, api_key):
        m_client = MagicMock()
        mock_create.current_slot = slot
        m_client.chat.completions.create = mock_create
        return m_client

    client._get_groq_client = mock_get_groq_client

    resp = client.generate([{"role": "user", "content": "Hello"}])

    # Assertions
    assert resp.content == "Mocked answer from key 2"
    assert resp.model == "qwen/qwen3.8-27b"  # Stays pinned!
    assert resp.provider == "Groq"          # Not marked fallback!
    assert call_records == ["groq#1", "groq#2"]
    assert groq_pool.is_cooling("groq#1") is True
    assert groq_pool.is_cooling("groq#2") is False

def test_all_keys_cooling_fallback_immediately_under_50ms():
    """
    When all Groq keys are already cooling down, verify immediate fallback
    to Gemini in under 50ms without any thread sleep.
    """
    now = 1000.0
    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
    ]
    groq_pool = KeyPool(provider="groq", slots=slots, clock=lambda: now)
    # Cool down all Groq keys
    groq_pool.mark_rate_limited("groq#1", retry_after_s=300.0)
    groq_pool.mark_rate_limited("groq#2", retry_after_s=300.0)

    gemini_slots = [KeySlot("gemini#1", "gemini_key_1")]
    gemini_pool = KeyPool(provider="gemini", slots=gemini_slots, clock=lambda: now)

    settings = build_test_settings()
    client = MultiProviderLLMClient(
        settings=settings,
        allow_long_backoff=False,
        max_backoff_s=1.0,
        groq_pool=groq_pool,
        gemini_pool=gemini_pool
    )

    # Mock Gemini client
    def mock_get_gemini_client(slot, api_key):
        m_client = MagicMock()
        m_resp = MagicMock()
        m_resp.text = "Gemini fallback reply"
        m_resp.usage_metadata = MagicMock(prompt_token_count=12, candidates_token_count=6)
        m_client.models.generate_content.return_value = m_resp
        return m_client

    client._get_gemini_client = mock_get_gemini_client

    t0 = time.perf_counter()
    resp = client.generate([{"role": "user", "content": "Test"}])
    elapsed_ms = (time.perf_counter() - t0) * 1000

    # Fell back to Gemini immediately
    assert resp.provider == "Google Gemini"
    assert resp.model == "gemini-3.5-flash-lite"
    assert resp.content == "Gemini fallback reply"
    assert elapsed_ms < 50.0  # Immediate fallback under 50ms!

def test_stt_rotates_on_429():
    """Verifies that GroqSTTAdapter rotates to groq#2 when groq#1 encounters a 429."""
    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
    ]
    groq_pool = KeyPool(provider="groq", slots=slots)
    settings = build_test_settings()
    adapter = GroqSTTAdapter(settings=settings, groq_pool=groq_pool)

    attempted_slots = []

    def mock_transcribe(*args, **kwargs):
        slot = getattr(mock_transcribe, "current_slot", "groq#1")
        attempted_slots.append(slot)
        if slot == "groq#1":
            raise RuntimeError("Error code: 429 - Groq STT TPM limit reached")
        m_resp = MagicMock()
        m_resp.text = "Transcribed text from key 2"
        m_resp.language = "en"
        return m_resp

    def mock_get_groq_client(slot, api_key):
        m_client = MagicMock()
        mock_transcribe.current_slot = slot
        m_client.audio.transcriptions.create = mock_transcribe
        return m_client

    adapter._get_groq_client = mock_get_groq_client

    import numpy as np
    dummy_audio = np.ones(16000, dtype=np.float32) * 0.1

    res = adapter.transcribe(dummy_audio)

    assert res.transcript == "Transcribed text from key 2"
    assert attempted_slots == ["groq#1", "groq#2"]
    assert groq_pool.is_cooling("groq#1") is True
    assert groq_pool.is_cooling("groq#2") is False

def test_daily_limit_groq_gemini_evaluator_and_correct_thresholds():
    """
    Mixed case:
      1. All Groq keys encounter daily limit (TPD) on evaluator call.
      2. Gemini evaluator takes over.
      3. Decision engine picks the fallback model thresholds (29.4 / 65.2), NOT pinned thresholds.
    """
    slots = [
        KeySlot("groq#1", "key_alpha"),
        KeySlot("groq#2", "key_beta"),
    ]
    groq_pool = KeyPool(provider="groq", slots=slots)
    # Cool down Groq keys with daily limit error
    groq_pool.mark_rate_limited("groq#1", retry_after_s=100.0, scope="daily")
    groq_pool.mark_rate_limited("groq#2", retry_after_s=100.0, scope="daily")

    gemini_slots = [KeySlot("gemini#1", "gemini_key_1")]
    gemini_pool = KeyPool(provider="gemini", slots=gemini_slots)

    settings = build_test_settings()
    evaluator = PerAnswerEvaluator(
        settings=settings,
        groq_pool=groq_pool,
        gemini_pool=gemini_pool
    )

    # Mock Gemini generation for evaluator
    def mock_get_gemini_client(slot, api_key):
        m_client = MagicMock()
        m_resp = MagicMock()
        # Returns score of 2.0 on Likert scale (which maps to 25.0/100)
        m_resp.text = '{"scores": {"relevance": 2.0, "depth_and_evidence": 2.0, "structure_and_clarity": 2.0, "professionalism": 2.0}, "ideal_points_covered": [], "ideal_points_missed": []}'
        m_client.models.generate_content.return_value = m_resp
        return m_client

    evaluator._get_gemini_client = mock_get_gemini_client

    # Evaluate an answer with fallback enabled
    res = evaluator.evaluate_answer(
        role="Software Developer",
        level="Mid",
        question="Tell me about yourself.",
        answer="I write Python microservices.",
        allow_fallback=True
    )

    # Evaluator flags:
    assert res.had_fallback is True
    assert res.model_used == "gemini-3.5-flash-lite"

    # Now verify decision engine picks fallback thresholds (t_low=29.4, t_high=65.2)
    engine = DecisionEngine(settings=settings)
    t_low, t_high = engine.get_thresholds_for_model(res.model_used)

    assert t_low == 29.4
    assert t_high == 65.2
