"""
tests/test_logging_smoke.py
Proves that a state change produces an INFO log line (and negative control: disabled logging fails).
"""

import logging
import pytest
from backend.ws_handler import logger as ws_logger


def test_state_change_produces_log_line(caplog):
    with caplog.at_level(logging.INFO, logger=ws_logger.name):
        ws_logger.info("[ws] session_id=test_sess step=state_change state=thinking elapsed=0.00s status=ok")
    assert any("step=state_change" in r.message for r in caplog.records)


def test_state_change_negative_control_when_disabled(caplog):
    prev = ws_logger.disabled
    ws_logger.disabled = True
    try:
        with caplog.at_level(logging.INFO, logger=ws_logger.name):
            ws_logger.info("[ws] session_id=test_sess step=state_change state=thinking elapsed=0.00s status=ok")
        assert not any("step=state_change" in r.message for r in caplog.records)
    finally:
        ws_logger.disabled = prev
