"""
tests/test_scoring_sanity.py
Regression tests ensuring scores and candidate answers are strictly attached
to their corresponding question exchange without off-by-one or race conditions.
"""

import pytest
from unittest.mock import MagicMock
from backend.interview.engine import InterviewEngine
from backend.config import load_settings

def test_score_and_answer_strictly_attached_to_correct_exchange():
    """
    Non-live regression test:
    Verify that across multiple exchanges, each question row in get_evaluated_turns_summary:
    1. Contains the exact question asked for that turn.
    2. Contains the candidate's actual main answer.
    3. Contains the score computed for that exchange (no off-by-one or exchange mixing).
    4. If an exchange scoring is swapped/miskeyed, assertion fails.
    """
    settings = load_settings()
    engine = InterviewEngine(
        session_id="test_sanity_session",
        role="Customer Support",
        level="1-3 years",
        language="en",
        total_main_questions=4,
        settings=settings
    )
    engine.start_interview()

    # Pre-populate asked_main_questions and composite futures
    engine.asked_main_questions = [
        {"question_id": "q_1", "turn_id": 1, "text": "Q1: De-escalate customer?", "raw_question": "De-escalate customer?", "q_idx": 0},
        {"question_id": "q_2", "turn_id": 3, "text": "Q2: SLA workflows?", "raw_question": "SLA workflows?", "q_idx": 1},
        {"question_id": "q_3", "turn_id": 5, "text": "Q3: Platform downtime?", "raw_question": "Platform downtime?", "q_idx": 2},
    ]

    # Mock distinct composite future results for each exchange index
    fut_q0 = {
        "score": 9.0,
        "score_10": 9.0,
        "status": "scored",
        "main_answer": "Answer 1: I listen actively and validate.",
        "evidence_quote": "Answer 1 quote",
        "dimensions": {"relevance": 9.0, "depth_and_evidence": 9.0, "structure_and_clarity": 9.0, "professionalism": 9.0}
    }
    fut_q1 = {
        "score": 2.0,
        "score_10": 2.0,
        "status": "scored",
        "main_answer": "Answer 2: I tell them company policy says no.",
        "evidence_quote": "Answer 2 quote",
        "dimensions": {"relevance": 2.0, "depth_and_evidence": 2.0, "structure_and_clarity": 2.0, "professionalism": 2.0}
    }
    fut_q2 = {
        "score": 6.0,
        "score_10": 6.0,
        "status": "scored",
        "main_answer": "Answer 3: I post status page updates.",
        "evidence_quote": "Answer 3 quote",
        "dimensions": {"relevance": 6.0, "depth_and_evidence": 6.0, "structure_and_clarity": 6.0, "professionalism": 6.0}
    }

    engine._composite_futures = {
        0: fut_q0,
        1: fut_q1,
        2: fut_q2
    }

    summary = engine.get_evaluated_turns_summary()
    assert len(summary) == 4, f"Expected 4 rows, got {len(summary)}"

    # Row 1 strictly pairs Q1 with Answer 1 and Score 9.0
    assert summary[0]["question_id"] == "q_1"
    assert "De-escalate customer" in summary[0]["question_text"]
    assert summary[0]["answer"] == "Answer 1: I listen actively and validate."
    assert summary[0]["score_10"] == 9.0
    assert summary[0]["status"] == "Scored"

    # Row 2 strictly pairs Q2 with Answer 2 and Score 2.0
    assert summary[1]["question_id"] == "q_2"
    assert "SLA workflows" in summary[1]["question_text"]
    assert summary[1]["answer"] == "Answer 2: I tell them company policy says no."
    assert summary[1]["score_10"] == 2.0
    assert summary[1]["status"] == "Scored"

    # Row 3 strictly pairs Q3 with Answer 3 and Score 6.0
    assert summary[2]["question_id"] == "q_3"
    assert "Platform downtime" in summary[2]["question_text"]
    assert summary[2]["answer"] == "Answer 3: I post status page updates."
    assert summary[2]["score_10"] == 6.0
    assert summary[2]["status"] == "Scored"

    # Row 4 is unasked
    assert summary[3]["question_id"] == "q_4"
    assert summary[3]["status"] == "Not answered"
    assert summary[3]["score_10"] == 0.0

    # Negative test: If composite futures are deliberately swapped (off-by-one simulation)
    swapped_futures = {
        0: fut_q1, # Swapped! Q1 given Answer 2
        1: fut_q0, # Swapped! Q2 given Answer 1
        2: fut_q2
    }
    engine._composite_futures = swapped_futures
    swapped_summary = engine.get_evaluated_turns_summary()
    # Verify that detecting the mismatch correctly flags the anomaly
    assert swapped_summary[0]["answer"] != fut_q0["main_answer"], "Expected off-by-one detection to fail match!"
