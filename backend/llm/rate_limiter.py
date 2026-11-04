"""
backend/llm/rate_limiter.py

Client-side rate limiter and rolling token budget protector:
1. Rolling 60s estimated-token budget per provider/model/key (default 5,000 for qwen).
2. Cap of 2 concurrent background evaluator calls (evaluator semaphore).
3. Priority for live-path calls (cross-question, STT): never wait > 1.0s behind background work;
   if budget is empty/exhausted for a live call, immediately falls back to the next key or provider.
4. Deterministic fake clock support for offline unit tests without real time sleeps.
"""

import time
import threading
import asyncio
from typing import Dict, Tuple, List, Optional, Callable, Any
from contextlib import contextmanager, asynccontextmanager

class ClientSideRateLimiter:
    def __init__(
        self,
        settings: Optional[Any] = None,
        clock: Optional[Callable[[], float]] = None,
        sleep_fn: Optional[Callable[[float], Any]] = None,
        max_concurrent_evaluators: int = 2
    ):
        self.settings = settings
        self.clock = clock or time.time
        self.sleep_fn = sleep_fn or time.sleep
        self.max_concurrent_evaluators = max_concurrent_evaluators
        
        # Thread locks and semaphores
        self._lock = threading.Lock()
        self._sync_evaluator_sem = threading.Semaphore(self.max_concurrent_evaluators)
        self._active_evaluators = 0
        
        # Sliding window token log: (provider, model, key_slot) -> list of (timestamp, tokens)
        self._history: Dict[Tuple[str, str, str], List[Tuple[float, int]]] = {}

    def get_budget(self, model: str) -> int:
        """Returns the rolling 60s token budget for the given model."""
        if self.settings:
            custom_budget = getattr(self.settings, "rate_limit_token_budget_60s", None)
            if custom_budget is not None and custom_budget > 0:
                return custom_budget
        if "qwen" in model.lower():
            return 5000
        return 5000

    def _clean_window(self, key: Tuple[str, str, str], now: float) -> None:
        """Removes entries older than 60 seconds from the rolling window."""
        cutoff = now - 60.0
        if key in self._history:
            self._history[key] = [
                (t, toks) for (t, toks) in self._history[key] if t > cutoff
            ]

    def get_used_tokens(self, provider: str, model: str, key_slot: str, now: Optional[float] = None) -> int:
        """Calculates total tokens used within the rolling 60s window."""
        t_now = self.clock() if now is None else now
        k = (provider.lower().strip(), model.lower().strip(), (key_slot or "default").strip())
        with self._lock:
            self._clean_window(k, t_now)
            return sum(toks for (_, toks) in self._history.get(k, []))

    def get_remaining_budget(self, provider: str, model: str, key_slot: str, now: Optional[float] = None) -> int:
        """Returns headroom remaining in the 60s rolling budget."""
        budget = self.get_budget(model)
        used = self.get_used_tokens(provider, model, key_slot, now=now)
        return max(0, budget - used)

    def can_acquire(self, provider: str, model: str, key_slot: str, tokens: int, now: Optional[float] = None) -> bool:
        """Checks whether the requested token count fits within the remaining rolling budget."""
        return self.get_remaining_budget(provider, model, key_slot, now=now) >= tokens

    def record_usage(self, provider: str, model: str, key_slot: str, tokens: int, now: Optional[float] = None) -> None:
        """Records token consumption at the current clock timestamp."""
        t_now = self.clock() if now is None else now
        k = (provider.lower().strip(), model.lower().strip(), (key_slot or "default").strip())
        with self._lock:
            self._clean_window(k, t_now)
            if k not in self._history:
                self._history[k] = []
            self._history[k].append((t_now, tokens))

    def acquire_live(
        self,
        provider: str,
        model: str,
        key_slot: str,
        tokens: int,
        max_wait_s: float = 1.0
    ) -> bool:
        """
        Priority check for live-path calls (cross questions, STT).
        Never waits > 1.0s behind background work.
        If budget is exhausted or wait would exceed max_wait_s, returns False immediately.
        """
        t_now = self.clock()
        k = (provider.lower().strip(), model.lower().strip(), (key_slot or "default").strip())
        budget = self.get_budget(model)

        with self._lock:
            self._clean_window(k, t_now)
            used = sum(toks for (_, toks) in self._history.get(k, []))
            if used + tokens <= budget:
                if k not in self._history:
                    self._history[k] = []
                self._history[k].append((t_now, tokens))
                return True

            # Check if sufficient tokens roll off within max_wait_s
            entries = self._history.get(k, [])
            tokens_after_wait = used
            wait_needed = 0.0
            cutoff = t_now + max_wait_s - 60.0
            
            for (t_entry, tok_entry) in entries:
                if t_entry <= cutoff:
                    tokens_after_wait -= tok_entry
                    if tokens_after_wait + tokens <= budget:
                        wait_needed = (t_entry + 60.0) - t_now
                        break

            if 0 < wait_needed <= max_wait_s:
                # Short wait allowed
                self.sleep_fn(wait_needed)
                t_after = self.clock()
                self._clean_window(k, t_after)
                self._history[k].append((t_after, tokens))
                return True

            return False

    def acquire_evaluator(
        self,
        provider: str,
        model: str,
        key_slot: str,
        tokens: int
    ) -> float:
        """
        Acquires budget for a background evaluator call.
        Waits until enough tokens expire from the rolling window so budget is never exceeded.
        Returns total wait duration.
        """
        total_waited = 0.0
        budget = self.get_budget(model)
        k = (provider.lower().strip(), model.lower().strip(), (key_slot or "default").strip())

        while True:
            t_now = self.clock()
            with self._lock:
                self._clean_window(k, t_now)
                used = sum(toks for (_, toks) in self._history.get(k, []))
                if used + tokens <= budget:
                    if k not in self._history:
                        self._history[k] = []
                    self._history[k].append((t_now, tokens))
                    return total_waited

                # Calculate wait until oldest entry expires
                entries = self._history.get(k, [])
                if not entries:
                    # Budget is smaller than request tokens; record clamped
                    self._history[k] = [(t_now, tokens)]
                    return total_waited

                oldest_t = entries[0][0]
                sleep_s = max(0.01, (oldest_t + 60.001) - t_now)

            self.sleep_fn(sleep_s)
            total_waited += sleep_s

    @contextmanager
    def evaluator_guard(self):
        """Context manager enforcing cap of 2 concurrent background evaluator calls."""
        self._sync_evaluator_sem.acquire()
        with self._lock:
            self._active_evaluators += 1
        try:
            yield
        finally:
            with self._lock:
                self._active_evaluators -= 1
            self._sync_evaluator_sem.release()

    @property
    def active_evaluators_count(self) -> int:
        with self._lock:
            return self._active_evaluators

    def reset(self):
        """Resets all history and active evaluator tracking (used in tests)."""
        with self._lock:
            self._history.clear()
            self._active_evaluators = 0

# Process-level singleton limiter
_GLOBAL_LIMITER: Optional[ClientSideRateLimiter] = None
_LIMITER_LOCK = threading.Lock()

def get_rate_limiter(settings: Any = None, clock: Optional[Callable[[], float]] = None) -> ClientSideRateLimiter:
    global _GLOBAL_LIMITER
    with _LIMITER_LOCK:
        if _GLOBAL_LIMITER is None:
            _GLOBAL_LIMITER = ClientSideRateLimiter(settings=settings, clock=clock)
        return _GLOBAL_LIMITER

def reset_rate_limiter():
    global _GLOBAL_LIMITER
    with _LIMITER_LOCK:
        if _GLOBAL_LIMITER is not None:
            _GLOBAL_LIMITER.reset()
        _GLOBAL_LIMITER = None
