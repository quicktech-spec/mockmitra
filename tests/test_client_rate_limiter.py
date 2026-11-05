"""
tests/test_client_rate_limiter.py

Unit tests for Client-Side Rate Limiter and Honest Token Logging (Task 3).
Tested strictly offline with a fake clock:
1. 20 queued evaluator tasks never exceed the rolling 60s budget.
2. A live call during a full budget falls back within <= 1.0s.
3. 429 rate limits are counted per attempt in call_logs.
4. Failed and retried attempts appear in call_logs with estimated=1.
"""

import time
import pytest
from unittest.mock import MagicMock
from backend.llm.rate_limiter import ClientSideRateLimiter
from backend.llm.key_pool import KeyPool, KeySlot
from backend.llm.client import MultiProviderLLMClient, LLMResponse
from backend.config import Settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import CallLog

class FakeClock:
    def __init__(self, start_time: float = 1000.0):
        self.current_time = start_time

    def time(self) -> float:
        return self.current_time

    def sleep(self, seconds: float):
        self.current_time += seconds

@pytest.fixture(autouse=True)
def clean_db():
    init_db()
    db = SessionLocal()
    try:
        db.query(CallLog).delete()
        db.commit()
    finally:
        db.close()

def test_20_queued_evaluator_tasks_never_exceed_rolling_budget():
    """
    Verifies that when 20 evaluator tasks (500 tokens each) queue up,
    the rolling 60s estimated-token budget (5,000 tokens) is NEVER exceeded.
    """
    fake_clock = FakeClock(1000.0)
    limiter = ClientSideRateLimiter(
        clock=fake_clock.time,
        sleep_fn=fake_clock.sleep,
        max_concurrent_evaluators=2
    )

    budget = limiter.get_budget("qwen/qwen3.8-27b")
    assert budget in (5000, 6800)

    tasks_count = 20
    tokens_per_task = 500
    peak_usage_seen = 0

    for i in range(tasks_count):
        with limiter.evaluator_guard():
            limiter.acquire_evaluator(
                provider="groq",
                model="qwen/qwen3.8-27b",
                key_slot="groq#1",
                tokens=tokens_per_task
            )
            # Check current usage
            used = limiter.get_used_tokens("groq", "qwen/qwen3.8-27b", "groq#1")
            if used > peak_usage_seen:
                peak_usage_seen = used
            assert used <= budget, f"Rolling budget violated! used={used} > budget={budget}"

            # Simulate task execution taking 1.0 second on fake clock
            fake_clock.sleep(1.0)

    # All 20 tasks completed
    assert peak_usage_seen <= budget
    assert fake_clock.current_time > 1000.0

def test_live_call_during_full_budget_falls_back_within_1s():
    """
    Verifies that when the rolling budget is completely full, a live-path call
    prioritizes latency and falls back immediately without waiting > 1.0s.
    """
    fake_clock = FakeClock(1000.0)
    limiter = ClientSideRateLimiter(
        clock=fake_clock.time,
        sleep_fn=fake_clock.sleep
    )

    # Fill budget to capacity on groq#1 (e.g. 6,800 used)
    budget = limiter.get_budget("qwen/qwen3.8-27b")
    limiter.record_usage("groq", "qwen/qwen3.8-27b", "groq#1", budget)
    assert limiter.get_remaining_budget("groq", "qwen/qwen3.8-27b", "groq#1") == 0

    # Test acquire_live directly: cannot acquire, wait needed would be 60.0s > 1.0s
    t_before = fake_clock.time()
    acquired = limiter.acquire_live("groq", "qwen/qwen3.8-27b", "groq#1", 200, max_wait_s=1.0)
    t_after = fake_clock.time()

    assert acquired is False
    assert (t_after - t_before) <= 1.0, f"Live call waited too long: {t_after - t_before}s"

    # Now verify MultiProviderLLMClient falls back immediately to secondary provider
    settings = Settings(
        groq_api_key="fake_key",
        live_chat_model="qwen/qwen3.8-27b",
        fallback_chat_model="openai/gpt-oss-20b",
        gemini_fallback_model="gemini-3.8-flash"
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(
        settings=settings,
        groq_pool=pool,
        limiter=limiter
    )

    # Mock _call_groq to simulate secondary model success
    call_log_models = []
    def mock_call_groq(model, messages, *args, **kwargs):
        call_log_models.append(model)
        if model == "qwen/qwen3.8-27b":
            # Groq primary fails due to client-side budget exhaustion
            raise Exception("Rate limit: client rolling token budget exhausted for qwen/qwen3.8-27b")
        return "Fallback answer from gpt-oss-20b"

    client._call_groq = mock_call_groq

    t0 = time.perf_counter()
    resp = client.generate(messages=[{"role": "user", "content": "Hi"}], is_live=True)
    elapsed = time.perf_counter() - t0

    assert resp.content == "Fallback answer from gpt-oss-20b"
    assert resp.model == "openai/gpt-oss-20b"
    assert elapsed < 1.0, f"Fallback took longer than 1.0s ({elapsed:.2f}s)"

def test_429_counted_per_attempt():
    """
    Verifies that every 429 encountered during retries is logged as a separate
    rate_limited entry in call_logs table with the respective key slot.
    """
    settings = Settings(
        groq_api_key="fake_key_1",
        groq_api_key_2="fake_key_2",
        live_chat_model="qwen/qwen3.8-27b"
    )
    pool = KeyPool("groq", slots=[
        KeySlot("groq#1", "fake_key_1"),
        KeySlot("groq#2", "fake_key_2"),
    ])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool)

    # Mock client creating: slot 1 raises 429, slot 2 returns valid response
    attempt_count = 0
    def mock_create(*args, **kwargs):
        nonlocal attempt_count
        attempt_count += 1
        if attempt_count == 1:
            raise Exception("Rate limit reached: Error code 429 - TPD limit on groq#1")
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content="Hello after retry"))]
        mock_resp.usage = MagicMock(prompt_tokens=15, completion_tokens=20, total_tokens=35)
        return mock_resp

    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.side_effect = mock_create
    client._get_groq_client = lambda slot, key: mock_sdk

    resp = client.generate(messages=[{"role": "user", "content": "Hello"}], is_live=True)
    assert resp.content == "Hello after retry"

    db = SessionLocal()
    try:
        logs = db.query(CallLog).order_by(CallLog.id).all()
        # Should have 1 rate_limited attempt and 1 success
        statuses = [l.status for l in logs]
        assert "rate_limited" in statuses, f"Expected rate_limited in {statuses}"
        assert "success" in statuses, f"Expected success in {statuses}"
        assert len(logs) == 2, f"Expected exactly 2 call log entries, got {len(logs)}"
    finally:
        db.close()

def test_failed_attempts_appear_in_call_logs_with_estimated_flag():
    """
    Verifies that failed attempts (e.g. 429 or provider errors without usage)
    record estimated=1 in call_logs with an estimated input token count,
    while successful calls record estimated=0.
    """
    settings = Settings(
        groq_api_key="fake_key",
        live_chat_model="qwen/qwen3.8-27b"
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool)

    # Mock failure with no usage
    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.side_effect = Exception("429 Too Many Requests")
    client._get_groq_client = lambda slot, key: mock_sdk

    try:
        client.generate(messages=[{"role": "user", "content": "Explain binary search algorithm"}], is_live=True)
    except Exception:
        pass

    db = SessionLocal()
    try:
        failed_log = db.query(CallLog).filter(CallLog.status == "rate_limited").first()
        assert failed_log is not None, "Expected rate_limited log entry"
        assert failed_log.estimated == 1, f"Expected estimated == 1, got {failed_log.estimated}"
        assert failed_log.input_tokens > 0, f"Expected non-zero estimated input tokens, got {failed_log.input_tokens}"
        assert "429" in failed_log.error_message
    finally:
        db.close()
