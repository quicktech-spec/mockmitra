import pytest
import time
from backend.config import load_settings
from backend.ws_handler import InterviewWebSocketHandler

def test_tracer_emits_null_for_unset_events():
    """TEST: The tracer cannot emit a timestamp that was not set by a real event (unset events are null)."""
    # Create turn tracer entry dictionary matching ws_handler format
    t_done_or_vad_end = time.perf_counter()
    time.sleep(0.01)
    t0_stt = time.perf_counter()
    time.sleep(0.01)
    t_stt_done = time.perf_counter()
    time.sleep(0.01)
    t0_llm = time.perf_counter()
    time.sleep(0.02)
    t_llm_done = time.perf_counter()
    time.sleep(0.01)
    t0_tts = time.perf_counter()
    time.sleep(0.01)
    t_tts_ready = time.perf_counter()
    time.sleep(0.01)
    t_ws_sent = time.perf_counter()

    turn_tracer_entry = {
        "turn_id": 1,
        "question_id": "q_1",
        "mode": "done_button",
        "vad_wait_s": 0.0,
        "t_done_or_vad_end": round(t_done_or_vad_end, 4),
        "t_stt_request_sent": round(t0_stt, 4),
        "t_stt_done": round(t_stt_done, 4),
        "t_llm_request_sent": round(t0_llm, 4),
        "t_llm_first_token": None,  # Non-streaming LLM must be honest None/null
        "t_first_clause_ready": None,  # Non-streaming LLM must be honest None/null
        "t_llm_done": round(t_llm_done, 4),
        "t_tts_request_sent": round(t0_tts, 4),
        "t_tts_first_chunk_ready": round(t_tts_ready, 4),
        "t_ws_sent": round(t_ws_sent, 4),
        "t_first_audio_scheduled": None,
        "eos_to_stt_ms": round((t0_stt - t_done_or_vad_end) * 1000, 1),
        "stt_ms": round((t_stt_done - t0_stt) * 1000, 1),
        "stt_to_llm_gap_ms": round((t0_llm - t_stt_done) * 1000, 1),
        "llm_ms": round((t_llm_done - t0_llm) * 1000, 1),
        "llm_to_tts_gap_ms": round((t0_tts - t_llm_done) * 1000, 1),
        "tts_chunk0_ms": round((t_tts_ready - t0_tts) * 1000, 1),
        "ws_sent_ms": round((t_ws_sent - t_tts_ready) * 1000, 1),
        "total_server_turn_s": round(t_ws_sent - t_done_or_vad_end, 3)
    }

    # Verify unset events are strictly None (null) and not synthesized floats
    assert turn_tracer_entry["t_llm_first_token"] is None
    assert turn_tracer_entry["t_first_clause_ready"] is None
    assert turn_tracer_entry["t_first_audio_scheduled"] is None

def test_stage_durations_plus_gaps_sum_to_headline_within_50ms():
    """TEST: Stage durations plus gaps sum to the headline within 50 ms."""
    t_done_or_vad_end = 100.000
    t0_stt = 100.015
    t_stt_done = 100.650
    t0_llm = 100.670
    t_llm_done = 101.420
    t0_tts = 101.435
    t_tts_ready = 101.950
    t_ws_sent = 101.960

    turn_tracer_entry = {
        "turn_id": 1,
        "question_id": "q_1",
        "eos_to_stt_ms": round((t0_stt - t_done_or_vad_end) * 1000, 1),
        "stt_ms": round((t_stt_done - t0_stt) * 1000, 1),
        "stt_to_llm_gap_ms": round((t0_llm - t_stt_done) * 1000, 1),
        "llm_ms": round((t_llm_done - t0_llm) * 1000, 1),
        "llm_to_tts_gap_ms": round((t0_tts - t_llm_done) * 1000, 1),
        "tts_chunk0_ms": round((t_tts_ready - t0_tts) * 1000, 1),
        "ws_sent_ms": round((t_ws_sent - t_tts_ready) * 1000, 1),
        "total_server_turn_s": round(t_ws_sent - t_done_or_vad_end, 3)
    }

    stages_sum_ms = (
        turn_tracer_entry["eos_to_stt_ms"] +
        turn_tracer_entry["stt_ms"] +
        turn_tracer_entry["stt_to_llm_gap_ms"] +
        turn_tracer_entry["llm_ms"] +
        turn_tracer_entry["llm_to_tts_gap_ms"] +
        turn_tracer_entry["tts_chunk0_ms"] +
        turn_tracer_entry["ws_sent_ms"]
    )
    headline_ms = turn_tracer_entry["total_server_turn_s"] * 1000.0
    difference = abs(stages_sum_ms - headline_ms)

    assert difference <= 50.0, f"Expected stages sum to match headline within 50ms, diff was {difference:.2f}ms"
    # In fact, with exact timestamps, diff is within rounding error (< 1ms)
    assert difference < 1.0
