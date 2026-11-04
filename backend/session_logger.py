"""
backend/session_logger.py

Session-level trace logger. Writes a per-session trace file to:
  logs/session_<session_id>.log

Logs:
- session_id, role, level, language
- turn_id, question_id, question text
- voice used for TTS
- all timestamped events (state_change, caption, audio_stream, vad_event, end_interview)
- NEVER logs API keys, secrets, or raw auth headers.
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

logger = logging.getLogger("ai_interviewer.session_logger")

LOGS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
os.makedirs(LOGS_DIR, exist_ok=True)

class SessionTracer:
    def __init__(self, session_id: str, role: str = "", level: str = "", voice: str = ""):
        self.session_id = session_id
        self.role = role
        self.level = level
        self.voice = voice
        self.log_file = os.path.join(LOGS_DIR, f"session_{session_id}.log")
        self._file = None
        self._init_log()

    def _get_file(self):
        if self._file is None or self._file.closed:
            self._file = open(self.log_file, "a", encoding="utf-8", buffering=8192)
        return self._file

    def close(self):
        if self._file and not self._file.closed:
            try:
                self._file.close()
            except Exception:
                pass

    def __del__(self):
        self.close()

    def _init_log(self):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "SESSION_INIT",
            "session_id": self.session_id,
            "role": self.role,
            "level": self.level,
            "voice": self.voice
        }
        self.log_event("SESSION_INIT", entry)

    def log_event(self, event_type: str, details: Dict[str, Any]):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event_type,
            "session_id": self.session_id,
            "role": self.role,
            "voice": self.voice,
            **details
        }
        # Sanitize any accidental secrets
        from backend.db.call_logger import sanitize_text
        for k in list(entry.keys()):
            if any(secret_term in k.lower() for secret_term in ["key", "token", "auth", "secret", "password"]):
                entry[k] = "[REDACTED]"
            elif isinstance(entry[k], str):
                entry[k] = sanitize_text(entry[k])

        try:
            f = self._get_file()
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.warning("Failed to write to session trace log %s: %s", self.log_file, e)

    def update_metadata(self, role: Optional[str] = None, level: Optional[str] = None, voice: Optional[str] = None):
        if role:
            self.role = role
        if level:
            self.level = level
        if voice:
            self.voice = voice
        self.log_event("METADATA_UPDATE", {
            "role": self.role,
            "level": self.level,
            "voice": self.voice
        })

    def log_turn_tracer(self, turn_id: int, timings: Dict[str, Any]):
        """Logs the exact stage timestamps for the per-turn latency tracer."""
        entry = {
            "turn_id": turn_id,
            **timings
        }
        self.log_event("PER_TURN_LATENCY_TRACER", entry)
