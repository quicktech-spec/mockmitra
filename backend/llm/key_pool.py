import re
import time
import hashlib
import logging
import threading
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Optional, Tuple, Callable, Any, Set

logger = logging.getLogger("ai_interviewer.key_pool")

def extract_org_id(error_message: Optional[str]) -> Optional[str]:
    """Extracts organization ID from error message strings (e.g. Groq 429)."""
    if not error_message:
        return None
    # Matches: in organization `org_01kkma...` or in organization org_01kkma...
    m = re.search(r"organization\s+[`'\"]?([a-zA-Z0-9_\-]+)[`'\"]?", error_message, re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return None

def hash_org_id(org_id: Optional[str]) -> Optional[str]:
    """Computes a short 8-char SHA-256 hash of an organization ID without storing the raw ID."""
    if not org_id:
        return None
    return hashlib.sha256(org_id.strip().encode("utf-8")).hexdigest()[:8]

def is_daily_limit_message(error_message: Optional[str], scope: Optional[str] = None) -> bool:
    """Checks whether the rate limit error pertains to daily token/request limits (TPD/RPD)."""
    if scope and scope.lower() == "daily":
        return True
    if not error_message:
        return False
    msg = error_message.lower()
    return any(indicator in msg for indicator in [
        "tokens per day",
        "tpd",
        "rpd",
        "requests per day",
        "daily",
        "tokens_per_day",
        "requests_per_day"
    ])

def calculate_seconds_to_utc_midnight(current_time: float) -> float:
    """Calculates remaining seconds from current timestamp until the next UTC midnight."""
    now_dt = datetime.fromtimestamp(current_time, tz=timezone.utc)
    midnight_dt = (now_dt + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return max(1.0, (midnight_dt - now_dt).total_seconds())

class KeySlot:
    def __init__(self, slot_id: str, api_key: str):
        self.slot_id: str = slot_id
        # Secret key stored internally; never displayed in logs, repr, or status
        self._api_key: str = api_key
        self.cooldown_until: float = 0.0
        self.cooldown_reason: Optional[str] = None
        self.org_hash: Optional[str] = None
        self.fail_count: int = 0

    @property
    def api_key(self) -> str:
        return self._api_key

    def is_cooling(self, now: float) -> bool:
        return self.cooldown_until > now

    def __repr__(self) -> str:
        # Never expose api_key in repr or str
        return f"<KeySlot {self.slot_id} cooldown_until={self.cooldown_until}>"

class KeyPool:
    def __init__(
        self,
        provider: str,
        slots: Optional[List[KeySlot]] = None,
        clock: Optional[Callable[[], float]] = None
    ):
        self.provider = provider
        self.slots: List[KeySlot] = slots or []
        self.clock: Callable[[], float] = clock or time.time
        self._lock = threading.Lock()
        self._current_idx: int = 0
        self._warned_pairs: Set[Tuple[str, str]] = set()

    @property
    def shared_org_slots(self) -> Set[str]:
        """Returns set of slot IDs that have been detected as sharing the same organization."""
        shared = set()
        org_map: Dict[str, List[str]] = {}
        for s in self.slots:
            if s.org_hash:
                org_map.setdefault(s.org_hash, []).append(s.slot_id)
        for org_h, slot_ids in org_map.items():
            if len(slot_ids) > 1:
                shared.update(slot_ids)
        return shared

    def next_available_key(self, exclude_slot: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
        """
        Returns (slot_id, api_key) for the next available, non-cooling key in round-robin order.
        If all keys are cooling or none loaded, returns (None, None).
        Thread-safe.
        """
        with self._lock:
            if not self.slots:
                return None, None

            now = self.clock()
            n = len(self.slots)

            # Look through all slots starting from _current_idx
            for i in range(n):
                idx = (self._current_idx + i) % n
                slot = self.slots[idx]

                if exclude_slot and slot.slot_id == exclude_slot:
                    continue

                if not slot.is_cooling(now):
                    # Advance pointer for subsequent calls
                    self._current_idx = (idx + 1) % n
                    return slot.slot_id, slot.api_key

            return None, None

    def mark_rate_limited(
        self,
        slot_id: str,
        retry_after_s: Optional[float] = None,
        scope: Optional[str] = None,
        error_message: Optional[str] = None
    ) -> float:
        """
        Marks a key slot as rate-limited with cooldown.
        Daily limit (TPD/RPD) cools until retry_after_s or next UTC midnight.
        Per-minute limit cools for retry_after_s capped at 60 s.
        Performs same-org detection if organization id is present in error message.
        Thread-safe. Never logs API keys.
        """
        with self._lock:
            target_slot = next((s for s in self.slots if s.slot_id == slot_id), None)
            if not target_slot:
                return 0.0

            now = self.clock()
            is_daily = is_daily_limit_message(error_message, scope)

            if is_daily:
                if retry_after_s and retry_after_s > 0:
                    wait_s = retry_after_s
                else:
                    wait_s = calculate_seconds_to_utc_midnight(now)
                reason = "daily_limit"
            else:
                raw_wait = retry_after_s if (retry_after_s and retry_after_s > 0) else 60.0
                wait_s = min(raw_wait, 60.0)
                reason = "per_minute_limit"

            target_slot.cooldown_until = now + wait_s
            target_slot.cooldown_reason = reason
            target_slot.fail_count += 1

            # Same-organization detection
            raw_org = extract_org_id(error_message)
            if raw_org:
                new_org_hash = hash_org_id(raw_org)
                target_slot.org_hash = new_org_hash

                # Check if any other slot shares this org_hash
                for other_slot in self.slots:
                    if other_slot.slot_id != target_slot.slot_id and other_slot.org_hash == new_org_hash:
                        pair = tuple(sorted([target_slot.slot_id, other_slot.slot_id]))
                        if pair not in self._warned_pairs:
                            self._warned_pairs.add(pair)
                            logger.warning(
                                "keys %s and %s share one organization limit; rotation will not add daily capacity",
                                pair[0], pair[1]
                            )

            return wait_s

    def mark_failed(self, slot_id: str, cooldown_s: float = 60.0) -> None:
        """Marks a key slot failed with a temporary cooldown. Thread-safe."""
        with self._lock:
            target_slot = next((s for s in self.slots if s.slot_id == slot_id), None)
            if target_slot:
                now = self.clock()
                target_slot.cooldown_until = now + cooldown_s
                target_slot.cooldown_reason = "failure"
                target_slot.fail_count += 1

    def is_cooling(self, slot_id: str) -> bool:
        """Checks if a specific slot is cooling down."""
        with self._lock:
            target_slot = next((s for s in self.slots if s.slot_id == slot_id), None)
            if not target_slot:
                return False
            return target_slot.is_cooling(self.clock())

    def reset_cooldowns(self) -> None:
        """Resets all cooldowns in the pool (useful for test isolation)."""
        with self._lock:
            for s in self.slots:
                s.cooldown_until = 0.0
                s.cooldown_reason = None
                s.fail_count = 0
            self._warned_pairs.clear()

    def get_health_status(self) -> Dict[str, Any]:
        """
        Returns telemetry dictionary for health endpoints.
        Guaranteed to contain zero secret key material.
        """
        with self._lock:
            now = self.clock()
            cooling_slots = [s.slot_id for s in self.slots if s.is_cooling(now)]
            shared_slots = list(self.shared_org_slots)

            return {
                "keys_loaded": len(self.slots),
                "keys_cooling": len(cooling_slots),
                "cooling_slots": cooling_slots,
                "has_shared_org": bool(shared_slots),
                "shared_slots": sorted(shared_slots)
            }

    @classmethod
    def from_settings(
        cls,
        provider: str,
        settings: Any,
        clock: Optional[Callable[[], float]] = None
    ) -> "KeyPool":
        """Constructs a KeyPool instance from loaded application settings."""
        slots = []
        p = provider.lower().strip()

        if p == "groq":
            candidates = [
                ("groq#1", getattr(settings, "groq_api_key", "")),
                ("groq#2", getattr(settings, "groq_api_key_2", "")),
                ("groq#3", getattr(settings, "groq_api_key_3", ""))
            ]
        elif p == "gemini":
            candidates = [
                ("gemini#1", getattr(settings, "gemini_api_key", "")),
                ("gemini#2", getattr(settings, "gemini_api_key_2", "")),
                ("gemini#3", getattr(settings, "gemini_api_key_3", ""))
            ]
        else:
            candidates = []

        for slot_id, key in candidates:
            k = (key or "").strip()
            if k:
                slots.append(KeySlot(slot_id, k))

        return cls(provider=p, slots=slots, clock=clock)

# Process-level singleton pool registry
_GLOBAL_POOLS: Dict[str, KeyPool] = {}
_REGISTRY_LOCK = threading.Lock()

def get_key_pool(provider: str, settings: Any = None, clock: Optional[Callable[[], float]] = None) -> KeyPool:
    """Retrieves or initializes the process-wide KeyPool for a provider."""
    p = provider.lower().strip()
    with _REGISTRY_LOCK:
        if p not in _GLOBAL_POOLS:
            if settings is None:
                from backend.config import load_settings
                settings = load_settings()
            _GLOBAL_POOLS[p] = KeyPool.from_settings(p, settings, clock=clock)
        return _GLOBAL_POOLS[p]

def reset_global_pools() -> None:
    """Resets the process-wide pool registry (used in tests)."""
    with _REGISTRY_LOCK:
        _GLOBAL_POOLS.clear()

def get_global_pool_health(settings: Any = None) -> Dict[str, Any]:
    """Returns combined health status across all configured key pools."""
    groq_pool = get_key_pool("groq", settings)
    gemini_pool = get_key_pool("gemini", settings)
    return {
        "groq": groq_pool.get_health_status(),
        "gemini": gemini_pool.get_health_status()
    }
