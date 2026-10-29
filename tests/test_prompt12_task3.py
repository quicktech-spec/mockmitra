import os
import re
import time
import asyncio
import pytest
from unittest.mock import MagicMock, patch
from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

def test_gemini_evaluator_simulated_30s_retry_delays_less_than_50ms():
    """
    Test: A simulated 'retry in 30s' on the Gemini evaluator never delays
    the live call by more than 50 ms (since wait > 1.0s aborts sleep immediately).
    """
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)

    mock_gemini = MagicMock()
    # Simulate Gemini 429 error requesting 30s retry
    mock_gemini.models.generate_content.side_effect = Exception("429 RESOURCE_EXHAUSTED: retry in 30.0s")
    evaluator._gemini_client = mock_gemini

    t0 = time.perf_counter()
    with pytest.raises(Exception):
        evaluator.evaluate_answer(
            role="Customer Support",
            level="1-3 years",
            question="How do you handle urgent tickets?",
            answer="I prioritize enterprise accounts first.",
            override_model="gemini-3.5-flash-lite",
            allow_long_backoff=False,
            max_backoff_s=1.0
        )
    elapsed = time.perf_counter() - t0
    # Must never delay live call by more than 50 ms
    assert elapsed < 0.050, f"Expected < 50ms on live 30s 429, took {elapsed * 1000:.1f}ms"

def test_gemini_evaluator_short_0_4s_request_sleeps_at_most_0_4s():
    """Test: A 0.4 s request sleeps at most 0.4 s on live path."""
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)

    mock_gemini = MagicMock()
    # First attempt raises 0.4s backoff, second attempt succeeds
    mock_success_resp = MagicMock()
    mock_success_resp.text = '{"scores": {"relevance": 4.0, "depth_and_evidence": 3.0, "structure_and_clarity": 4.0, "professionalism": 4.0, "overall": 7.5}}'
    mock_gemini.models.generate_content.side_effect = [
        Exception("429 RESOURCE_EXHAUSTED: retry in 0.4s"),
        mock_success_resp
    ]
    evaluator._gemini_client = mock_gemini

    t0 = time.perf_counter()
    eval_res = evaluator.evaluate_answer(
        role="Customer Support",
        level="1-3 years",
        question="How do you handle urgent tickets?",
        answer="I prioritize enterprise accounts first.",
        override_model="gemini-3.5-flash-lite",
        allow_long_backoff=False,
        max_backoff_s=1.0
    )
    elapsed = time.perf_counter() - t0
    # Must sleep at most ~0.4s (plus small execution overhead, strictly under 0.60s)
    assert 0.35 <= elapsed < 0.60, f"Expected ~0.4s backoff sleep, took {elapsed:.3f}s"
    assert eval_res.scores.relevance == 4.0

def test_event_loop_keeps_ticking_during_simulated_429():
    """Test: The event loop keeps ticking during simulated 429 background evaluation."""
    from backend.interview.engine import InterviewEngine
    settings = load_settings()
    engine = InterviewEngine(
        session_id="test_loop_ticking",
        role="Customer Support",
        level="1-3 years",
        settings=settings
    )

    async def _run_async_test():
        ticks = 0
        async def ticker():
            nonlocal ticks
            for _ in range(10):
                await asyncio.sleep(0.01)
                ticks += 1

        ticker_task = asyncio.create_task(ticker())

        # Simulate running candidate turn in background thread
        with patch.object(engine.evaluator, "evaluate_answer", side_effect=Exception("429 rate limit")):
            await asyncio.to_thread(engine.process_candidate_turn, "My answer under 429")

        await ticker_task
        assert ticks >= 8, f"Expected event loop ticks >= 8, got {ticks}"

    asyncio.run(_run_async_test())

def test_no_uncapped_variable_time_sleep_on_live_paths():
    """Grep backend/ for time.sleep with a variable duration on live paths and fail if cap is not applied."""
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    backend_src = os.path.join(backend_dir, "backend")

    sleep_pattern = re.compile(r"time\.sleep\(([^)]+)\)")
    violations = []

    for root, _, files in os.walk(backend_src):
        for fn in files:
            if not fn.endswith(".py"):
                continue
            path = os.path.join(root, fn)
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for idx, line in enumerate(lines, start=1):
                m = sleep_pattern.search(line)
                if m:
                    arg = m.group(1).strip()
                    # Variable sleep durations on live path must be guarded by allow_long_backoff / long_backoff or capped at 1.0s
                    if "wait" in arg or "attempt" in arg or "*" in arg:
                        # Check surrounding lines for cap guard
                        context = "".join(lines[max(0, idx - 15):idx])
                        if "allow_long_backoff" not in context and "long_backoff" not in context and "max_backoff_s" not in context and "<=" not in context and "min(" not in context:
                            rel_path = os.path.relpath(path, backend_dir)
                            violations.append(f"{rel_path}:{idx}: {line.strip()}")

    assert not violations, f"Found uncapped variable time.sleep on live path: {violations}"
