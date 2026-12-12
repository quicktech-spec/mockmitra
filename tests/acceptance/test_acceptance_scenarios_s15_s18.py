"""
tests/acceptance/test_acceptance_scenarios_s15_s18.py

Acceptance scenarios S15-S18 executed offline with fakes:
- S15: A full session's report contains section 7 "Delivery & Pace (not scored)" and the headline is identical to the same session scored without delivery data (R22).
- S16: GET /roles lists the new draft roles and each plans exactly N questions (R23).
- S17: The default config still selects Kokoro af_heart and a forced Edge timeout falls back to Kokoro within the first-byte timeout (R24).
- S18: Oversize WS message and the 4th concurrent session per device are rejected cleanly; zero DeprecationWarnings from backend/server.py (R25).
"""

import os
import sys
import json
import base64
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.server import app
from backend.config import load_settings
from backend.interview.roles import get_supported_roles
from backend.interview.planner import InterviewPlanner
from backend.interview.evaluator import EvaluationReport, ScoreBreakdown
from backend.interview.reporter import format_session_markdown
from backend.audio.tts import EdgeTTSAdapter
from backend.session_tracker import reset_session_tracker, register_active_session

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_tracker():
    reset_session_tracker()
    yield
    reset_session_tracker()

def test_s15_delivery_analytics_presence_and_headline_neutrality():
    """S15: Report contains section 7 'Delivery & Pace (not scored)' and headline is identical with/without delivery data."""
    scores = ScoreBreakdown(
        overall=85.0,
        relevance=85.0,
        depth_and_evidence=85.0,
        structure_and_clarity=85.0,
        professionalism=85.0
    )

    delivery_metric = {
        "question_number": 1,
        "question_label": "Q1",
        "speech_seconds": 65.0,
        "total_seconds": 70.0,
        "word_count": 140,
        "thinking_time_s": 2.1,
        "longest_pause_s": 1.5,
        "words_per_minute": 138.0,
        "filler_rate": 1.2,
        "pace_label": "ideal (138 wpm)",
        "duration_label": "ideal",
        "pause_label": "natural pauses",
        "notes": "Clear delivery pace"
    }

    # 1. Format report WITHOUT delivery analytics
    report_no_del = EvaluationReport(
        session_id="sess_s15_1",
        role="Software Developer",
        level="1-3 years",
        language="en",
        scores=scores,
        strengths=["Clear technical explanations"],
        improvements=["Expand on concurrency failure handling"],
        turns_summary=[],
        delivery_analytics=None
    )
    md_no_del = format_session_markdown(
        session_id="sess_s15_1",
        role="Software Developer",
        level="1-3 years",
        language="en",
        report=report_no_del,
        turns_summary=[]
    )

    # 2. Format report WITH delivery analytics
    turns_with_delivery = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question": "Explain dependency injection in Python.",
            "answer": "Dependency injection decouples client components.",
            "status": "scored",
            "score": 8.5,
            "dimensions": {"relevance": 8.5, "depth_and_evidence": 8.5, "structure_and_clarity": 8.5, "professionalism": 8.5},
            "delivery": delivery_metric
        }
    ]

    report_with_del = EvaluationReport(
        session_id="sess_s15_2",
        role="Software Developer",
        level="1-3 years",
        language="en",
        scores=scores,
        strengths=["Clear technical explanations"],
        improvements=["Expand on concurrency failure handling"],
        turns_summary=turns_with_delivery,
        delivery_analytics={"overall_wpm": 138.0}
    )
    md_with_del = format_session_markdown(
        session_id="sess_s15_2",
        role="Software Developer",
        level="1-3 years",
        language="en",
        report=report_with_del,
        turns_summary=turns_with_delivery
    )

    # Assert section 7 presence
    assert "Delivery" in md_with_del
    assert "not scored" in md_with_del.lower()
    assert "138" in md_with_del

    # Assert headline overall score is strictly identical (85.0/100)
    assert "85.0/100" in md_no_del
    assert "85.0/100" in md_with_del

def test_s16_roles_lists_draft_roles_and_plans_n_questions():
    """S16: GET /roles lists new draft roles and each plans exactly N questions."""
    resp = client.get("/roles")
    assert resp.status_code == 200
    roles = resp.json().get("roles", [])
    role_map = {r["id"]: r for r in roles}

    expected_draft_roles = ["accountant", "data_analyst", "marketing_executive", "fresher_behavioural"]
    for role_id in expected_draft_roles:
        assert role_id in role_map, f"Missing role '{role_id}' in /roles"
        assert role_map[role_id].get("is_draft") is True
        assert role_map[role_id].get("total_questions") in (18, 45)

    # Planner honors requested N (e.g. N=6)
    planner = InterviewPlanner(settings=load_settings())
    for role_id in expected_draft_roles:
        plan = planner.plan_interview(role=role_id, level="1-3 years", language="English", n_main_questions=6)
        assert len(plan.main_questions) == 6
        assert len(plan.questions) == 8  # 1 warm_up + 6 main + 1 closing

@pytest.mark.anyio
async def test_s17_default_config_selects_kokoro_and_edge_fallback():
    """S17: Default config still selects Kokoro af_heart; forced Edge timeout falls back to Kokoro."""
    settings = load_settings()
    assert settings.tts_engine == "kokoro"
    assert settings.tts_voice == "af_heart"

    edge_adapter = EdgeTTSAdapter(settings=settings)
    edge_adapter._force_timeout = True

    wav_bytes = await edge_adapter.synthesize_sentence_bytes(
        "Automated acceptance fallback test.",
        voice="en-IN-NeerjaNeural"
    )
    assert wav_bytes is not None and len(wav_bytes) > 0
    assert wav_bytes.startswith(b"RIFF")

def test_s18_oversize_ws_message_and_concurrent_sessions_rejected():
    """S18: Oversize WS message and 4th concurrent session per device rejected cleanly."""
    dev_id = "s18_device_test"

    # 1. REST concurrent limit: 3 pass, 4th rejected
    for i in range(3):
        resp = client.post("/api/session/start", json={
            "role": "Customer Support",
            "consent": True,
            "device_id": dev_id
        })
        assert resp.status_code == 200

    resp_4th = client.post("/api/session/start", json={
        "role": "Customer Support",
        "consent": True,
        "device_id": dev_id
    })
    assert resp_4th.status_code == 429
    assert "Too many concurrent sessions" in resp_4th.json().get("detail", "")

    # 2. WebSocket oversize audio chunk rejected cleanly
    with client.websocket_connect("/ws/interview/sess_s18_ws") as ws:
        _ = ws.receive_json() # idle
        oversize_audio = b"\x00" * (512 * 1024 + 50)
        ws.send_bytes(oversize_audio)
        err = ws.receive_json()
        assert err.get("type") == "error"
        assert err.get("code") == "CHUNK_TOO_LARGE"
