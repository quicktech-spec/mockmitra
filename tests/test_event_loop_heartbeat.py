import asyncio
import time
import pytest

def test_heartbeat_during_offthread_retry():
    """
    V12: Heartbeat test.
    While a 3-second blocking retry operation runs off-thread,
    an asyncio heartbeat task ticking every 50ms must show no gap > 250ms.
    """
    async def _runner():
        heartbeat_times = []
        stop_event = asyncio.Event()

        async def heartbeat():
            while not stop_event.is_set():
                heartbeat_times.append(time.perf_counter())
                await asyncio.sleep(0.050)

        def simulate_blocking_retry():
            # Simulates report-time retry or synchronous evaluation
            time.sleep(3.0)
            return {"status": "scored", "score_10": 7.5}

        hb_task = asyncio.create_task(heartbeat())

        # Run the 3-second retry off-thread
        result = await asyncio.to_thread(simulate_blocking_retry)
        assert result["status"] == "scored"

        stop_event.set()
        await hb_task

        assert len(heartbeat_times) >= 20, f"Expected >= 20 heartbeat ticks in 3s, got {len(heartbeat_times)}"

        gaps = [
            heartbeat_times[i + 1] - heartbeat_times[i]
            for i in range(len(heartbeat_times) - 1)
        ]
        max_gap = max(gaps)
        # Target: No gap > 250 ms (0.250s)
        assert max_gap <= 0.250, f"Event loop stalled! Max heartbeat gap was {max_gap * 1000:.1f}ms > 250ms"

    asyncio.run(_runner())
