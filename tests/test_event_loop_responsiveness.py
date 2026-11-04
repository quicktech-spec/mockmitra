"""
tests/test_event_loop_responsiveness.py
Proves that during simulated 429 retries with backoff delays,
the asyncio event loop is never blocked and concurrent tasks keep ticking.
"""

import asyncio
import time
import pytest
from unittest.mock import MagicMock
from backend.llm.client import MultiProviderLLMClient, LLMResponse

def test_event_loop_stays_responsive_during_429_retry():
    """
    Verifies that when MultiProviderLLMClient retries a simulated 429 (e.g. 0.5s backoff),
    a concurrent background ticking task continues to tick on the event loop.
    """
    async def _async_test():
        from backend.llm.key_pool import KeyPool, KeySlot
        isolated_pool = KeyPool("groq", slots=[KeySlot("groq#1", "mock_key")])
        client = MultiProviderLLMClient(
            allow_long_backoff=False,
            max_backoff_s=2.0,
            groq_pool=isolated_pool
        )
        
        # Mock groq client: first attempt throws 429 with retry in 0.4s, second succeeds
        mock_groq = MagicMock()
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content="Success after retry"))]
        mock_resp.usage = MagicMock(prompt_tokens=10, completion_tokens=10)
        
        call_count = 0
        def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("Rate limit reached: Error code 429 - try again in 0.40s")
            return mock_resp
        
        mock_groq.chat.completions.create.side_effect = side_effect
        client._groq_client = mock_groq

        ticks = 0
        stop_ticker = False

        async def ticker():
            nonlocal ticks, stop_ticker
            while not stop_ticker:
                ticks += 1
                await asyncio.sleep(0.04)

        # Launch ticker task concurrently
        ticker_task = asyncio.create_task(ticker())

        try:
            t0 = time.perf_counter()
            # Execute agenerate which handles retry via thread execution
            res = await client.agenerate(
                messages=[{"role": "user", "content": "Hello"}],
                max_backoff_s=2.0
            )
            elapsed = time.perf_counter() - t0
            
            assert res.content == "Success after retry"
            assert call_count == 2
            assert elapsed >= 0.35, f"Expected backoff delay, got {elapsed:.2f}s"
            
            # Ticker MUST have ticked multiple times during the backoff!
            assert ticks >= 5, f"Event loop was blocked! Ticker only ticked {ticks} times during {elapsed:.2f}s."
        finally:
            stop_ticker = True
            await ticker_task

    asyncio.run(_async_test())
