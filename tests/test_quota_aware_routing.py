"""
tests/test_quota_aware_routing.py

Unit tests for Prompt R1:
1. Routing order respected per call-type:
   - cross_question: openai/gpt-oss-20b -> qwen/qwen3.8-27b -> gemini-3.5-flash-lite
   - evaluator: qwen/qwen3.8-27b -> gemini-3.5-flash-lite
   - report_text: openai/gpt-oss-120b -> gemini-3.5-flash-lite
2. Model whose daily budget is exhausted is skipped immediately without sleeping.
3. Daily budget resets at 00:00 UTC with fake clock.
4. Rate limiter defaults to per-model 85% limits (6,800 TPM, 25 RPM, 17 RPM for Whisper).
5. /health exposes daily budgets without leaking secret keys.
6. Cross-question calls never use evaluator model (qwen) unless gpt-oss-20b is exhausted/fails.
"""

import time
import pytest
from unittest.mock import MagicMock
from datetime import datetime, timezone
from backend.llm.rate_limiter import ClientSideRateLimiter, MODEL_LIMITS
from backend.llm.key_pool import KeyPool, KeySlot
from backend.llm.client import MultiProviderLLMClient, LLMResponse
from backend.config import Settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import CallLog

class FakeClock:
    def __init__(self, start_timestamp: float = 1730000000.0):
        self.current_time = start_timestamp

    def time(self) -> float:
        return self.current_time

    def sleep(self, seconds: float):
        self.current_time += seconds

@pytest.fixture
def clean_test_logs():
    init_db()
    db = SessionLocal()
    max_id = db.query(CallLog.id).order_by(CallLog.id.desc()).first()
    cutoff_id = max_id[0] if max_id else 0
    db.close()
    yield
    db = SessionLocal()
    try:
        db.query(CallLog).filter(CallLog.id > cutoff_id).delete()
        db.commit()
    finally:
        db.close()

def test_limiter_uses_real_per_model_limits():
    """Verifies 85% budgets from real Groq limits."""
    limiter = ClientSideRateLimiter()

    # Qwen 27B
    assert limiter.get_model_limits("qwen/qwen3.8-27b")["tpm_budget"] == 6800
    assert limiter.get_rpm_budget("qwen/qwen3.8-27b") == 25
    assert limiter.get_daily_token_budget("qwen/qwen3.8-27b") == 170000
    assert limiter.get_daily_requests_budget("qwen/qwen3.8-27b") == 850

    # GPT-OSS 20B
    assert limiter.get_budget("openai/gpt-oss-20b") == 6800
    assert limiter.get_rpm_budget("openai/gpt-oss-20b") == 25
    assert limiter.get_daily_token_budget("openai/gpt-oss-20b") == 170000

    # Whisper
    whisper_limits = limiter.get_model_limits("whisper-large-v3-turbo")
    assert whisper_limits["rpm_budget"] == 17
    assert whisper_limits["daily_audio_sec_budget"] == 24000

def test_routing_order_per_call_type():
    """
    Verifies that generate() selects the primary model configured in routing:
    - cross_question -> openai/gpt-oss-20b
    - evaluator -> qwen/qwen3.8-27b
    - report_text -> openai/gpt-oss-120b
    """
    settings = Settings(
        groq_api_key="fake_key",
        routing={
            "evaluator": [
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ],
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ],
            "report_text": [
                {"provider": "groq", "model": "openai/gpt-oss-120b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ]
        }
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool)

    called_models = []
    def mock_call_groq(model, messages, *args, **kwargs):
        called_models.append(model)
        return f"Response from {model}"

    client._call_groq = mock_call_groq

    # 1. cross_question
    called_models.clear()
    resp = client.generate(messages=[{"role": "user", "content": "Hi"}], call_type="cross_question")
    assert resp.model == "openai/gpt-oss-20b"
    assert called_models == ["openai/gpt-oss-20b"]

    # 2. evaluator
    called_models.clear()
    resp = client.generate(messages=[{"role": "user", "content": "Score"}], call_type="evaluator")
    assert resp.model == "qwen/qwen3.8-27b"
    assert called_models == ["qwen/qwen3.8-27b"]

    # 3. report_text
    called_models.clear()
    resp = client.generate(messages=[{"role": "user", "content": "Report"}], call_type="report_text")
    assert resp.model == "openai/gpt-oss-120b"
    assert called_models == ["openai/gpt-oss-120b"]

def test_cross_question_never_uses_evaluator_unless_fallback():
    """
    Verifies that cross-question calls invoke openai/gpt-oss-20b and never
    touch the evaluator model (qwen/qwen3.8-27b) unless gpt-oss-20b fails.
    """
    settings = Settings(
        groq_api_key="fake_key",
        routing={
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"},
                {"provider": "gemini", "model": "gemini-3.5-flash-lite"}
            ]
        }
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool)

    # When gpt-oss-20b succeeds:
    invoked = []
    def mock_success(model, *args, **kwargs):
        invoked.append(model)
        return "Answer"
    client._call_groq = mock_success

    client.generate(messages=[{"role": "user", "content": "Hi"}], call_type="cross_question")
    assert "qwen/qwen3.8-27b" not in invoked
    assert invoked == ["openai/gpt-oss-20b"]

    # When gpt-oss-20b fails, it falls back to qwen/qwen3.8-27b:
    invoked.clear()
    def mock_fallback(model, *args, **kwargs):
        invoked.append(model)
        if model == "openai/gpt-oss-20b":
            raise Exception("500 Server Error")
        return "Fallback answer from qwen"
    client._call_groq = mock_fallback

    resp = client.generate(messages=[{"role": "user", "content": "Hi"}], call_type="cross_question")
    assert resp.model == "qwen/qwen3.8-27b"
    assert invoked == ["openai/gpt-oss-20b", "qwen/qwen3.8-27b"]

def test_exhausted_model_skipped_immediately_without_sleep():
    """
    Verifies that when a model's daily budget is exhausted, it is skipped
    immediately in 0 ms without sleep and routes to the fallback model.
    """
    fake_clock = FakeClock(1730000000.0)
    limiter = ClientSideRateLimiter(clock=fake_clock.time, sleep_fn=fake_clock.sleep)

    # Exhaust openai/gpt-oss-20b daily budget (170,000 tokens)
    limiter.record_usage("groq", "openai/gpt-oss-20b", "groq#1", 170000)
    assert limiter.is_daily_budget_exhausted("openai/gpt-oss-20b") is True

    settings = Settings(
        groq_api_key="fake_key",
        routing={
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"}
            ]
        }
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool, limiter=limiter)

    called_models = []
    def mock_call_groq(model, *args, **kwargs):
        called_models.append(model)
        return f"Response from {model}"
    client._call_groq = mock_call_groq

    t_before = time.perf_counter()
    resp = client.generate(messages=[{"role": "user", "content": "Question"}], call_type="cross_question")
    elapsed = time.perf_counter() - t_before

    assert elapsed < 0.1, f"Skipping exhausted model took too long: {elapsed:.3f}s"
    assert resp.model == "qwen/qwen3.8-27b"
    # openai/gpt-oss-20b was never even called because it was skipped upfront
    assert called_models == ["qwen/qwen3.8-27b"]

def test_daily_budget_resets_at_00_00_utc():
    """
    Verifies that daily budget exhaustion automatically clears at 00:00:00 UTC
    using a deterministic fake clock.
    """
    # 2026-11-05 23:59:58 UTC
    t_235958 = datetime(2026, 11, 5, 23, 59, 58, tzinfo=timezone.utc).timestamp()
    fake_clock = FakeClock(t_235958)
    limiter = ClientSideRateLimiter(clock=fake_clock.time, sleep_fn=fake_clock.sleep)

    # Exhaust daily budget on 2026-11-05
    limiter.record_usage("groq", "qwen/qwen3.8-27b", "groq#1", 170000)
    assert limiter.is_daily_budget_exhausted("qwen/qwen3.8-27b") is True

    # Advance clock by 10 seconds past midnight to 2026-11-06 00:00:08 UTC
    fake_clock.sleep(10.0)

    # In the new UTC day, usage for qwen is 0 and is_daily_budget_exhausted is False!
    assert limiter.get_current_utc_date_str() == "2026-11-06"
    assert limiter.is_daily_budget_exhausted("qwen/qwen3.8-27b") is False
    usage = limiter.get_daily_usage("qwen/qwen3.8-27b")
    assert usage["tokens"] == 0

def test_health_shows_budgets_without_secrets():
    """
    Verifies that /health response includes 'daily_budgets' and zero API keys.
    """
    from fastapi.testclient import TestClient
    from backend.server import app

    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200

    data = response.json()
    assert "daily_budgets" in data
    budgets = data["daily_budgets"]
    assert "qwen/qwen3.8-27b" in budgets
    assert "openai/gpt-oss-20b" in budgets
    assert "openai/gpt-oss-120b" in budgets
    assert "whisper-large-v3-turbo" in budgets

    # Ensure no secrets leaked
    raw_text = response.text.lower()
    for forbidden in ["gsk_", "aiza", "fake_key", "secret"]:
        assert forbidden not in raw_text, f"Secret detected in /health: {forbidden}"
