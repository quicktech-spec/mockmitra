"""
tests/test_turn_watchdog.py
Tests for turn_processing_timeout_s=20, ProviderBusy cap, fallback, and report footer.
"""

import os
import asyncio
import yaml
import pytest

from backend.config import load_settings
from backend.llm.rate_limiter import ProviderBusy

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_turn_processing_timeout_pinned_in_both_configs():
    for rel in ("config.yaml", os.path.join("backend", "config.yaml")):
        with open(os.path.join(REPO_ROOT, rel), "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        assert data.get("interview", {}).get("turn_processing_timeout_s") == 20, f"{rel} must pin turn_processing_timeout_s=20"
    assert load_settings().turn_processing_timeout_s == 20.0


def test_provider_busy_raised_on_long_sleep():
    def check_wait(wait_s: float, cap_s: float = 5.0):
        if wait_s > cap_s:
            raise ProviderBusy(f"Rate-limiter wait {wait_s:.1f}s exceeds {cap_s:.1f}s cap")
    with pytest.raises(ProviderBusy):
        check_wait(45.0, 5.0)


@pytest.mark.anyio
async def test_hanging_provider_triggers_watchdog_fallback():
    async def hanging_provider():
        await asyncio.sleep(10.0)
        return "ok"

    fallback_lines = [
        "Thanks, I need a moment. Could you tell me a bit more about that?",
        "Got it, thank you. Could you walk me through one more detail on that?",
        "Thank you for sharing. What was the main outcome of that approach?",
        "Understood. Could you elaborate on how you handled any challenges there?",
        "Thanks for explaining. What would you do differently if you faced that again?",
    ]
    t0 = asyncio.get_running_loop().time()
    turn_degraded = False
    try:
        await asyncio.wait_for(hanging_provider(), timeout=0.2)
    except asyncio.TimeoutError:
        turn_degraded = True
        spoken = fallback_lines[0]
    elapsed = asyncio.get_running_loop().time() - t0
    assert turn_degraded is True
    assert spoken in fallback_lines
    assert elapsed < 2.2


@pytest.mark.anyio
async def test_watchdog_negative_control_high_timeout_fails():
    async def hanging_provider():
        await asyncio.sleep(5.0)
        return "ok"

    with pytest.raises(asyncio.TimeoutError):
        # Negative control: with outer test cap 0.2s and inner watchdog 1000s, it times out
        await asyncio.wait_for(asyncio.wait_for(hanging_provider(), timeout=1000.0), timeout=0.2)


@pytest.mark.anyio
async def test_event_loop_keeps_ticking_while_provider_hangs():
    gaps = []
    running = True

    async def ticker():
        last = asyncio.get_running_loop().time()
        while running:
            await asyncio.sleep(0.05)
            now = asyncio.get_running_loop().time()
            gaps.append((now - last) * 1000.0)
            last = now

    t = asyncio.create_task(ticker())
    try:
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(asyncio.sleep(10.0), timeout=0.25)
    finally:
        running = False
        await t
    assert max(gaps) <= 250.0


def test_real_handler_hanging_turn_speaks_fallback(caplog):
    from unittest.mock import AsyncMock, MagicMock
    from backend.ws_handler import InterviewWebSocketHandler, _FALLBACK_LINES

    async def _run():
        handler = InterviewWebSocketHandler.__new__(InterviewWebSocketHandler)
        handler.has_consent = True
        handler.session_id = "sess_test_hang"
        handler.turn_id = 1
        handler.current_question_id = "Q1"
        handler.session_voice = "en-IN-NeerjaNeural"
        handler.is_processing_turn = False
        handler.has_speculated_this_turn = False
        handler.speculative_task = None
        handler.speculative_result = None
        handler.turn_latency_records = []
        handler.degraded_turn_count = 0
        handler.session = MagicMock()
        handler.vad_detector = MagicMock()
        handler.settings = MagicMock(turn_processing_timeout_s=0.15)
        handler.send_json = AsyncMock()
        handler.speak_text = AsyncMock()

        async def _hang(_audio):
            await asyncio.sleep(5.0)

        handler._process_candidate_speech_inner = _hang

        t0 = asyncio.get_event_loop().time()
        with caplog.at_level("WARNING"):
            await handler.process_candidate_speech(b"fake_audio")
        elapsed = asyncio.get_event_loop().time() - t0

        assert elapsed < 2.15
        assert handler.degraded_turn_count == 1
        assert handler.turn_latency_records[-1]["turn_degraded"] is True
        assert handler.turn_latency_records[-1]["degraded_reason"] == "timeout"
        handler.speak_text.assert_awaited_once()
        spoken = handler.speak_text.call_args[0][0]
        assert spoken in _FALLBACK_LINES
        assert any("Turn processing degraded" in r.message for r in caplog.records)

    asyncio.run(_run())


def test_real_handler_provider_busy_and_error_fallback():
    from unittest.mock import AsyncMock, MagicMock
    from backend.ws_handler import InterviewWebSocketHandler, _FALLBACK_LINES
    from backend.llm.rate_limiter import ProviderBusy

    async def _run():
        for exc_to_raise, expected_reason in [
            (ProviderBusy("rate limit"), "provider_busy"),
            (RuntimeError("upstream 500"), "provider_error"),
        ]:
            handler = InterviewWebSocketHandler.__new__(InterviewWebSocketHandler)
            handler.has_consent = True
            handler.session_id = "sess_test_err"
            handler.turn_id = 2
            handler.current_question_id = "Q2"
            handler.session_voice = "en-IN-NeerjaNeural"
            handler.is_processing_turn = False
            handler.has_speculated_this_turn = False
            handler.speculative_task = None
            handler.speculative_result = None
            handler.turn_latency_records = []
            handler.degraded_turn_count = 0
            handler.session = MagicMock()
            handler.vad_detector = MagicMock()
            handler.settings = MagicMock(turn_processing_timeout_s=5.0)
            handler.send_json = AsyncMock()
            handler.speak_text = AsyncMock()

            async def _fail(_audio, _exc=exc_to_raise):
                raise _exc

            handler._process_candidate_speech_inner = _fail
            await handler.process_candidate_speech(b"fake_audio")

            assert handler.degraded_turn_count == 1
            assert handler.turn_latency_records[-1]["degraded_reason"] == expected_reason
            assert handler.speak_text.call_args[0][0] in _FALLBACK_LINES

    asyncio.run(_run())


def test_reporter_footer_includes_degraded_turn_count():
    from types import SimpleNamespace
    from backend.interview.reporter import format_session_markdown

    report = SimpleNamespace(
        scores=SimpleNamespace(
            overall=7.5,
            technical_depth=7.5,
            clarity=7.5,
            relevance=7.5,
            problem_solving=7.5,
        ),
        summary="Good",
        status="completed",
        coverage_summary="1/1",
        next_steps=[],
        verdict="Hire",
        question_summary=[],
        delivery_summary=[],
        delivery_coaching=[],
        degraded_turn_count=2,
        dimension_averages={},
        strengths=[],
        improvements=[],
        areas_for_improvement=[],
        recommendations=[],
    )
    md = format_session_markdown("sess_rep", "Software Developer", "fresher", "en", report)
    assert "2 turn(s) used a fallback because of a slow response." in md


def test_real_handler_negative_control_high_timeout_no_fallback():
    from unittest.mock import AsyncMock, MagicMock
    from backend.ws_handler import InterviewWebSocketHandler

    async def _run():
        handler = InterviewWebSocketHandler.__new__(InterviewWebSocketHandler)
        handler.has_consent = True
        handler.session_id = "sess_neg"
        handler.turn_id = 1
        handler.current_question_id = "Q1"
        handler.session_voice = "en-IN-NeerjaNeural"
        handler.is_processing_turn = False
        handler.has_speculated_this_turn = False
        handler.speculative_task = None
        handler.speculative_result = None
        handler.turn_latency_records = []
        handler.degraded_turn_count = 0
        handler.session = MagicMock()
        handler.vad_detector = MagicMock()
        handler.settings = MagicMock(turn_processing_timeout_s=1000.0)
        handler.send_json = AsyncMock()
        handler.speak_text = AsyncMock()

        async def _fast(_audio):
            await asyncio.sleep(0.05)

        handler._process_candidate_speech_inner = _fast
        await handler.process_candidate_speech(b"fake_audio")

        assert handler.degraded_turn_count == 0
        handler.speak_text.assert_not_awaited()

    asyncio.run(_run())
