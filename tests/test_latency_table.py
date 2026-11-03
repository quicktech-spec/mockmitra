import pytest
from scripts.audit.latency_table import validate_and_compute, NEUTRAL_ACKS

def test_latency_table_math_from_raw_timestamps():
    turns = [
        {
            "turn_id": 1,
            "turn_kind": "planned",
            "mode": "done",
            "t_last_voiced_frame": 100.0,
            "t_eos_event": 100.05,
            "t_ack_first_audio_client": 100.15,
            "t_first_audio_client": 102.05,
            "ack_text": "Okay."
        },
        {
            "turn_id": 2,
            "turn_kind": "cross",
            "mode": "vad",
            "t_last_voiced_frame": 200.0,
            "t_eos_event": 204.05,
            "t_ack_first_audio_client": 204.10,
            "t_first_audio_client": 206.50,
            "ack_text": "Understood."
        }
    ]

    res = validate_and_compute(turns)
    assert res["v01_pass"] is True
    assert res["v02_pass"] is True
    assert res["total_turns"] == 2

    # Turn 1 (Done): (a) from EOS = 2.0s, (b) from last voiced = 2.05s
    r1 = res["rows"][0]
    assert round(r1["ack_lat_a"], 3) == 0.100
    assert round(r1["first_audio_a"], 3) == 2.000
    assert round(r1["first_audio_b"], 3) == 2.050

    # Turn 2 (VAD): VAD wait = 4.05s
    # (a) from EOS = 2.45s, (b) from last voiced = 6.50s
    # (b) - (a) strictly equals vad_wait!
    r2 = res["rows"][1]
    assert round(r2["vad_wait_s"], 3) == 4.050
    assert round(r2["first_audio_a"], 3) == 2.450
    assert round(r2["first_audio_b"], 3) == 6.500
    assert abs(r2["first_audio_b"] - (r2["first_audio_a"] + r2["vad_wait_s"])) < 1e-6

def test_missing_last_voiced_frame_raises():
    bad_turns = [
        {
            "turn_id": 1,
            "turn_kind": "planned",
            "mode": "done",
            "t_last_voiced_frame": None, # Missing!
            "t_eos_event": 100.05,
            "t_ack_first_audio_client": 100.15,
            "t_first_audio_client": 102.05,
            "ack_text": "Okay."
        }
    ]
    with pytest.raises(ValueError, match="has null timestamp for 't_last_voiced_frame'"):
        validate_and_compute(bad_turns)

def test_missing_eos_event_raises():
    bad_turns = [
        {
            "turn_id": 1,
            "turn_kind": "planned",
            "mode": "done",
            "t_last_voiced_frame": 100.0,
            "t_eos_event": None,
            "t_ack_first_audio_client": 100.15,
            "t_first_audio_client": 102.05,
            "ack_text": "Okay."
        }
    ]
    with pytest.raises(ValueError, match="has null timestamp for 't_eos_event'"):
        validate_and_compute(bad_turns)

def test_vad_wait_below_4s_fails_v01():
    turns = [
        {
            "turn_id": 1,
            "turn_kind": "cross",
            "mode": "vad",
            "t_last_voiced_frame": 100.0,
            "t_eos_event": 101.50, # Only 1.5s silence wait!
            "t_ack_first_audio_client": 101.55,
            "t_first_audio_client": 103.50,
            "ack_text": "Noted."
        }
    ]
    res = validate_and_compute(turns)
    assert res["v01_pass"] is False, "Expected V01 to fail when VAD wait is under 4.0s"

def test_non_neutral_ack_fails_v02():
    turns = [
        {
            "turn_id": 1,
            "turn_kind": "planned",
            "mode": "done",
            "t_last_voiced_frame": 100.0,
            "t_eos_event": 100.05,
            "t_ack_first_audio_client": 100.15,
            "t_first_audio_client": 102.05,
            "ack_text": "That was an amazing and fantastic answer!" # Non-neutral!
        }
    ]
    res = validate_and_compute(turns)
    assert res["v02_pass"] is False, "Expected V02 to fail when ack is not neutral"
from backend.config import load_settings

def test_default_vad_wait_config_is_at_least_4s():
    settings = load_settings()
    assert settings.end_of_speech_silence_s >= 4.0, f"Configured default VAD silence wait {settings.end_of_speech_silence_s} is below 4.0s!"
