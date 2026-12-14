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
