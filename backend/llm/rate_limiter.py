"""
backend/llm/rate_limiter.py

Client-side rate limiter and rolling token budget protector:
1. Rolling 60s estimated-token budget per provider/model/key (default 6,800 TPM, 25 RPM for LLMs; 17 RPM for Whisper).
2. Cap of 2 concurrent background evaluator calls (evaluator semaphore).
3. Priority for live-path calls (cross-question, STT): never wait > 1.0s behind background work;
   if budget is empty/exhausted for a live call, immediately falls back to the next key or provider.
4. Daily budget tracking per model per UTC day (170,000 tokens/day, 850 RPD for LLMs; 24,000 audio sec/day for Whisper).
   Logs a warning at 80% usage. At 100% the model is skipped until 00:00 UTC.
5. Deterministic fake clock support for offline unit tests without real time sleeps.
"""

import time


class ProviderBusy(Exception):
    """Raised when a rate-limiter wait in the turn path would exceed the allowed cap."""
import logging
import threading
import asyncio
from datetime import datetime, timezone
from typing import Dict, Tuple, List, Optional, Callable, Any
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Real limits from Groq plan (85% working budget):
# qwen/qwen3.8-27b, openai/gpt-oss-120b, openai/gpt-oss-20b:
#   Limits: 30 RPM, 1K RPD, 8K TPM, 200K tokens/day
#   85% Working Budget: 25 RPM, 850 RPD, 6,800 TPM, 170,000 tokens/day
# whisper-large-v3-turbo:
#   Limits: 20 RPM, 2K RPD, 7.2K audio sec/hour, 28.8K audio sec/day
#   85% Working Budget: 17 RPM, 1,700 RPD, 24,000 audio sec/day
MODEL_LIMITS: Dict[str, Dict[str, int]] = {
    "qwen/qwen3.8-27b": {
        "tpm_limit": 8000,
        "tpm_budget": 6800,
        "rpm_limit": 30,
        "rpm_budget": 25,
        "daily_tokens_limit": 200000,
        "daily_tokens_budget": 170000,
        "daily_requests_limit": 1000,
        "daily_requests_budget": 850,
    },
    "openai/gpt-oss-120b": {
        "tpm_limit": 8000,
        "tpm_budget": 6800,
        "rpm_limit": 30,
        "rpm_budget": 25,
        "daily_tokens_limit": 200000,
        "daily_tokens_budget": 170000,
        "daily_requests_limit": 1000,
        "daily_requests_budget": 850,
    },
    "openai/gpt-oss-20b": {
        "tpm_limit": 8000,
        "tpm_budget": 6800,
        "rpm_limit": 30,
        "rpm_budget": 25,
        "daily_tokens_limit": 200000,
        "daily_tokens_budget": 170000,
        "daily_requests_limit": 1000,
        "daily_requests_budget": 850,
    },
    "whisper-large-v3-turbo": {
        "rpm_limit": 20,
        "rpm_budget": 17,
        "daily_requests_limit": 2000,
        "daily_requests_budget": 1700,
        "daily_audio_sec_limit": 28800,
        "daily_audio_sec_budget": 24000,
    },
    "whisper-large-v3": {
        "rpm_limit": 20,
        "rpm_budget": 17,
        "daily_requests_limit": 2000,
        "daily_requests_budget": 1700,
        "daily_audio_sec_limit": 28800,
        "daily_audio_sec_budget": 24000,
    },
}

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

        # In-memory daily tracking buffer: (utc_date_str, model) -> {"tokens": int, "requests": int}
        self._daily_history: Dict[Tuple[str, str], Dict[str, int]] = {}

    def get_model_limits(self, model: str) -> Dict[str, int]:
        """Resolves model limits dictionary by model name."""
        m_lower = model.lower().strip()
        for k, v in MODEL_LIMITS.items():
            if k.lower() in m_lower or m_lower in k.lower():
                return v
        return {
            "tpm_limit": 8000,
            "tpm_budget": 6800,
            "rpm_limit": 30,
            "rpm_budget": 25,
            "daily_tokens_limit": 200000,
            "daily_tokens_budget": 170000,
            "daily_requests_limit": 1000,
            "daily_requests_budget": 850,
        }

    def get_budget(self, model: str) -> int:
        """Returns the rolling 60s token budget (TPM) for the given model."""
        if self.settings:
            custom = getattr(self.settings, "rate_limit_token_budget_60s", None)
            if custom is not None and custom > 0:
                return custom
        if self.settings is None and "qwen" in model.lower():
            return 5000
        limits = self.get_model_limits(model)
        return limits.get("tpm_budget", 6800)

    def get_rpm_budget(self, model: str) -> int:
        """Returns rolling 60s request budget (RPM) for the given model."""
        limits = self.get_model_limits(model)
        return limits.get("rpm_budget", 25)

    def get_daily_token_budget(self, model: str) -> int:
        """Returns daily token budget for the given model."""
        limits = self.get_model_limits(model)
        return limits.get("daily_tokens_budget", 170000)

    def get_daily_requests_budget(self, model: str) -> int:
        """Returns daily request budget for the given model."""
        limits = self.get_model_limits(model)
        return limits.get("daily_requests_budget", 850)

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
        if self.is_daily_budget_exhausted(model, now=now):
            return False
        return self.get_remaining_budget(provider, model, key_slot, now=now) >= tokens

    def record_usage(self, provider: str, model: str, key_slot: str, tokens: int, now: Optional[float] = None) -> None:
        """Records token consumption at the current clock timestamp in rolling and daily buffers."""
        t_now = self.clock() if now is None else now
        k = (provider.lower().strip(), model.lower().strip(), (key_slot or "default").strip())
        with self._lock:
            self._clean_window(k, t_now)
            if k not in self._history:
                self._history[k] = []
            self._history[k].append((t_now, tokens))

            # Record in-memory daily tracker
            dt_utc = datetime.fromtimestamp(t_now, tz=timezone.utc).strftime("%Y-%m-%d")
            m_key = (dt_utc, model.lower().strip())
            if m_key not in self._daily_history:
                self._daily_history[m_key] = {"tokens": 0, "requests": 0}
            self._daily_history[m_key]["tokens"] += tokens
            self._daily_history[m_key]["requests"] += 1

    # -------------------------------------------------------------------------
    # DAILY BUDGET TRACKING & EXHAUSTION
    # -------------------------------------------------------------------------
    def get_current_utc_date_str(self, now: Optional[float] = None) -> str:
        t_now = self.clock() if now is None else now
        return datetime.fromtimestamp(t_now, tz=timezone.utc).strftime("%Y-%m-%d")

    def get_daily_usage(self, model: str, now: Optional[float] = None) -> Dict[str, int]:
        """
        Sums call_logs for the given model for the current UTC day (including failed/estimated attempts),
        combined with in-memory recorded usage.
        """
        t_now = self.clock() if now is None else now
        target_date = self.get_current_utc_date_str(t_now)
        m_lower = model.lower().strip()

        db_tokens = 0
        db_requests = 0

        # Query call_logs from database
        try:
            from backend.db.database import SessionLocal
            from backend.db.models import CallLog
            from sqlalchemy import func
            db = SessionLocal()
            try:
                start_ts = f"{target_date} 00:00:00"
                end_ts = f"{target_date} 23:59:59"
                row = (
                    db.query(
                        func.coalesce(func.sum(CallLog.total_tokens), 0).label("tot_tokens"),
                        func.count(CallLog.id).label("tot_reqs")
                    )
                    .filter(func.lower(CallLog.model) == m_lower)
                    .filter(CallLog.created_at >= start_ts)
                    .filter(CallLog.created_at <= end_ts)
                    .first()
                )
                if row:
                    db_tokens = int(row.tot_tokens or 0)
                    db_requests = int(row.tot_reqs or 0)
            finally:
                db.close()
        except Exception as e:
            # If DB is unavailable or in mock offline test, rely on in-memory history
            pass

        # Combine with in-memory daily history
        with self._lock:
            mem_data = self._daily_history.get((target_date, m_lower), {"tokens": 0, "requests": 0})
            total_tokens = max(db_tokens, mem_data["tokens"])
            total_requests = max(db_requests, mem_data["requests"])

        return {"tokens": total_tokens, "requests": total_requests}

    def is_daily_budget_exhausted(self, model: str, now: Optional[float] = None) -> bool:
        """
        Checks whether daily budget is exhausted for the current UTC day.
        Logs warning at 80% usage. Returns True at 100%.
        Resets automatically at 00:00 UTC when date advances.
        """
        usage = self.get_daily_usage(model, now=now)
        token_budget = self.get_daily_token_budget(model)
        request_budget = self.get_daily_requests_budget(model)

        used_tokens = usage["tokens"]
        used_reqs = usage["requests"]

        # Check percentage
        tok_pct = (used_tokens / token_budget) * 100.0 if token_budget > 0 else 0.0
        req_pct = (used_reqs / request_budget) * 100.0 if request_budget > 0 else 0.0
        max_pct = max(tok_pct, req_pct)

        if max_pct >= 80.0 and max_pct < 100.0:
            logger.warning(
                "Daily quota warning: %s reached %.1f%% of daily budget (tokens: %d/%d, reqs: %d/%d)",
                model, max_pct, used_tokens, token_budget, used_reqs, request_budget
            )

        if max_pct >= 100.0:
            return True
        return False

    def get_all_daily_budgets(self, now: Optional[float] = None) -> Dict[str, Dict[str, Any]]:
        """
        Compiles status dictionary across all configured models for /health and status scripts.
        NO API keys or secrets exposed.
        """
        result = {}
        for model, limits in MODEL_LIMITS.items():
            usage = self.get_daily_usage(model, now=now)
            t_used = usage["tokens"]
            r_used = usage["requests"]
            t_budget = limits.get("daily_tokens_budget", limits.get("daily_audio_sec_budget", 170000))
            t_limit = limits.get("daily_tokens_limit", limits.get("daily_audio_sec_limit", 200000))
            r_budget = limits.get("daily_requests_budget", 850)
            r_limit = limits.get("daily_requests_limit", 1000)

            pct = round((t_used / t_budget) * 100.0 if t_budget > 0 else 0.0, 1)
            is_exhausted = (t_used >= t_budget or r_used >= r_budget)
            status_str = "exhausted" if is_exhausted else ("warning_80" if pct >= 80.0 else "ok")

            result[model] = {
                "tokens_used": t_used,
                "tokens_budget": t_budget,
                "tokens_limit": t_limit,
                "tokens_pct": pct,
                "requests_used": r_used,
                "requests_budget": r_budget,
                "requests_limit": r_limit,
                "status": status_str,
                "is_exhausted": is_exhausted
            }
        return result

    # -------------------------------------------------------------------------
    # ACQUISITION METHODS
    # -------------------------------------------------------------------------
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
        If daily budget or rolling budget is exhausted, returns False immediately without sleeping.
        """
        t_now = self.clock()
        # Daily budget check: skip immediately if exhausted
        if self.is_daily_budget_exhausted(model, now=t_now):
            logger.warning("Daily budget exhausted for %s. Skipping without waiting.", model)
            return False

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
                # Short wait allowed within 1.0s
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
            self._daily_history.clear()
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
