import logging
from backend.ws_handler import InterviewWebSocketHandler


def test_ws_audio_rx_and_state_change_logged(caplog):
    handler = InterviewWebSocketHandler.__new__(InterviewWebSocketHandler)
    handler.session_id = "sess_log_test"
    handler.turn_id = 1
    handler.current_question_id = "Q1"
    handler.current_state = "idle"
    handler.tracer = None

    with caplog.at_level(logging.INFO, logger="ai_interviewer.ws"):
        handler._record_audio_rx(320)
        handler._record_audio_rx(320)

    assert any("AUDIO_RX session=sess_log_test frames=1 bytes=320" in r.message for r in caplog.records)


def test_start_session_invalid_difficulty_fresher_falls_back_to_adaptive(caplog, monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock, MagicMock
    import backend.db.call_logger as call_logger
    monkeypatch.setattr(call_logger, "get_today_cost", lambda: 0.0)

    async def _run():
        handler = InterviewWebSocketHandler.__new__(InterviewWebSocketHandler)
        handler.session_id = "sess_diff_fallback"
        handler.turn_id = 0
        handler.current_question_id = None
        handler.current_state = "idle"
        handler.tracer = None
        handler.websocket = MagicMock(headers={}, query_params={})
        from backend.config import load_settings
        handler.settings = load_settings()
        handler.send_json = AsyncMock()
        handler.set_state = AsyncMock()
        handler.ack_manager = MagicMock(prewarm=AsyncMock())
        handler.tts_manager = MagicMock(adapter=MagicMock(), prewarm_acks=AsyncMock())
        handler.engine = MagicMock(main_questions=["q1"], start_interview=MagicMock(return_value="Warmup?"))
        handler.speak_text = AsyncMock()

        # Non-string garbage still errors
        await handler.handle_start_session({"consent": True, "difficulty": 123})
        handler.set_state.assert_awaited_with("error")

        # String level "fresher" in difficulty falls back to adaptive with WARNING
        handler.set_state.reset_mock()
        with caplog.at_level(logging.WARNING, logger="ai_interviewer.ws"):
            await handler.handle_start_session({"consent": True, "difficulty": "fresher", "role": "accountant", "level": "fresher"})
        assert handler.difficulty_mode == "adaptive"
        assert handler.difficulty_fallback is True
        assert any("INVALID_DIFFICULTY_FALLBACK" in r.message for r in caplog.records)

    asyncio.run(_run())
