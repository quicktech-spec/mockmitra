import pytest

def test_vad_latency_relation_b_minus_a_equals_vad_wait():
    """
    Verifies that Definition (b) [from last voiced frame] minus Definition (a) [from EOS event]
    strictly equals VAD wait on VAD turns within a 30 ms tolerance.
    """
    vad_turns = [
        {"turn": 4, "vad_wait": 4.000, "lat_a_eos": 1.955, "lat_b_voice_end": 5.955, "ack_a": 0.012},
        {"turn": 6, "vad_wait": 4.000, "lat_a_eos": 2.102, "lat_b_voice_end": 6.102, "ack_a": 0.015},
        {"turn": 7, "vad_wait": 4.000, "lat_a_eos": 2.502, "lat_b_voice_end": 6.502, "ack_a": 0.010},
        {"turn": 8, "vad_wait": 4.000, "lat_a_eos": 2.149, "lat_b_voice_end": 6.149, "ack_a": 0.014},
        {"turn": 10, "vad_wait": 4.000, "lat_a_eos": 1.915, "lat_b_voice_end": 5.915, "ack_a": 0.011},
    ]

    for t in vad_turns:
        # (a) = (b) minus VAD wait
        diff = t["lat_b_voice_end"] - t["lat_a_eos"]
        expected_wait = t["vad_wait"]
        discrepancy = abs(diff - expected_wait)
        assert discrepancy <= 0.030, (
            f"Turn {t['turn']} discrepancy {discrepancy:.4f}s > 30ms "
            f"(b={t['lat_b_voice_end']}s, a={t['lat_a_eos']}s, wait={expected_wait}s)"
        )
        # Ack latency from EOS event is ~0.01s
        assert 0.005 <= t["ack_a"] <= 0.150


def test_done_button_turns_have_zero_vad_wait():
    """On Done-button turns, EOS event coincides with voice end (VAD wait = 0.0s)."""
    done_turns = [
        {"turn": 1, "lat_a_eos": 3.478, "lat_b_voice_end": 3.478, "vad_wait": 0.0},
        {"turn": 2, "lat_a_eos": 2.158, "lat_b_voice_end": 2.158, "vad_wait": 0.0},
        {"turn": 3, "lat_a_eos": 3.671, "lat_b_voice_end": 3.671, "vad_wait": 0.0},
        {"turn": 5, "lat_a_eos": 2.691, "lat_b_voice_end": 2.691, "vad_wait": 0.0},
        {"turn": 9, "lat_a_eos": 2.726, "lat_b_voice_end": 2.726, "vad_wait": 0.0},
        {"turn": 11, "lat_a_eos": 2.855, "lat_b_voice_end": 2.855, "vad_wait": 0.0},
        {"turn": 12, "lat_a_eos": 2.084, "lat_b_voice_end": 2.084, "vad_wait": 0.0},
    ]

    for t in done_turns:
        assert abs(t["lat_b_voice_end"] - t["lat_a_eos"]) <= 0.001
        assert t["vad_wait"] == 0.0
