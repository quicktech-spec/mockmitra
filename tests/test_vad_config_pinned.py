"""
tests/test_vad_config_pinned.py

Pinned configuration tests for end_of_speech_silence_s = 3.0s.
See docs/decisions/2026-12-12-silence-wait-3s.md.
"""

import os
import yaml

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT_CFG = os.path.join(REPO_ROOT, "config.yaml")
BACKEND_CFG = os.path.join(REPO_ROOT, "backend", "config.yaml")
DECISION_DOC = "docs/decisions/2026-12-12-silence-wait-3s.md"


def test_backend_config_yaml_pinned_to_3_0s():
    """Reads backend/config.yaml directly (bypassing is_pytest) and pins 3.0s."""
    with open(BACKEND_CFG, "r", encoding="utf-8") as f:
        backend_data = yaml.safe_load(f) or {}
    with open(ROOT_CFG, "r", encoding="utf-8") as f:
        root_data = yaml.safe_load(f) or {}

    b_vad = backend_data.get("vad", {})
    r_vad = root_data.get("vad", {})

    assert b_vad.get("end_of_speech_silence_s") == 3.0, (
        f"backend/config.yaml vad.end_of_speech_silence_s must be 3.0 "
        f"(see {DECISION_DOC}), got {b_vad.get('end_of_speech_silence_s')}"
    )
    assert b_vad.get("silence_after_speech_s") == b_vad.get("end_of_speech_silence_s"), (
        f"backend/config.yaml silence_after_speech_s must equal end_of_speech_silence_s "
        f"(see {DECISION_DOC})"
    )
    assert r_vad.get("silence_after_speech_s") == r_vad.get("end_of_speech_silence_s"), (
        f"config.yaml silence_after_speech_s must equal end_of_speech_silence_s "
        f"(see {DECISION_DOC})"
    )


def test_root_and_backend_config_agree_on_silence_wait():
    """Root config.yaml and backend/config.yaml must agree on end_of_speech_silence_s and silence_after_speech_s."""
    with open(BACKEND_CFG, "r", encoding="utf-8") as f:
        b_vad = (yaml.safe_load(f) or {}).get("vad", {})
    with open(ROOT_CFG, "r", encoding="utf-8") as f:
        r_vad = (yaml.safe_load(f) or {}).get("vad", {})

    assert r_vad.get("end_of_speech_silence_s") == b_vad.get("end_of_speech_silence_s"), (
        f"Mismatch on end_of_speech_silence_s: root={r_vad.get('end_of_speech_silence_s')} "
        f"vs backend={b_vad.get('end_of_speech_silence_s')} (see {DECISION_DOC})"
    )
    assert r_vad.get("silence_after_speech_s") == b_vad.get("silence_after_speech_s"), (
        f"Mismatch on silence_after_speech_s: root={r_vad.get('silence_after_speech_s')} "
        f"vs backend={b_vad.get('silence_after_speech_s')} (see {DECISION_DOC})"
    )
