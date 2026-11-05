"""
backend/session_tracker.py

Centralized tracking for:
- Concurrent active sessions per device_id or IP (default max 3)
- Session start rate limiting per IP per minute (default max 10)
"""

import time
from typing import Dict, Set, List

_IP_STARTS: Dict[str, List[float]] = {}
_ACTIVE_DEVICE_SESSIONS: Dict[str, Set[str]] = {}

def check_ip_rate_limit(client_ip: str, max_starts: int = 10, window_s: float = 60.0) -> bool:
    """Returns True if request is within rate limit; False if rate limit exceeded."""
    now = time.time()
    starts = _IP_STARTS.setdefault(client_ip, [])
    # Prune timestamps older than window
    starts = [t for t in starts if now - t < window_s]
    _IP_STARTS[client_ip] = starts
    if len(starts) >= max_starts:
        return False
    starts.append(now)
    return True

def get_active_sessions_count(device_id_or_ip: str) -> int:
    """Returns the number of currently active sessions for this device/IP."""
    return len(_ACTIVE_DEVICE_SESSIONS.get(device_id_or_ip, set()))

def register_active_session(device_id_or_ip: str, session_id: str):
    """Registers an active session for the given device/IP."""
    if not device_id_or_ip or not session_id:
        return
    _ACTIVE_DEVICE_SESSIONS.setdefault(device_id_or_ip, set()).add(session_id)

def unregister_active_session(device_id_or_ip: str, session_id: str):
    """Removes an active session for the given device/IP."""
    if not device_id_or_ip or not session_id:
        return
    if device_id_or_ip in _ACTIVE_DEVICE_SESSIONS:
        _ACTIVE_DEVICE_SESSIONS[device_id_or_ip].discard(session_id)
        if not _ACTIVE_DEVICE_SESSIONS[device_id_or_ip]:
            del _ACTIVE_DEVICE_SESSIONS[device_id_or_ip]

def reset_session_tracker():
    """Resets all tracking state (used in test teardown)."""
    _IP_STARTS.clear()
    _ACTIVE_DEVICE_SESSIONS.clear()
