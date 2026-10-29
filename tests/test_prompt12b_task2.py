import pytest
from unittest.mock import MagicMock
from backend.config import load_settings
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import (
    InterviewEvaluator,
    EvaluationReport,
    ScoreBreakdown,
    _finalize_evaluation_report,
    is_valid_candidate_answer
)
from backend.interview.reporter import format_session_markdown


def test_repeat_prompt_does_not_overwrite_planned_question_text():
    """
    Test: After a repeat prompt (e.g. 'I didn't catch that. Could you please repeat your answer?'),
    the report row for that question shows the original planned text, NOT the system prompt.
    """
    settings = load_settings()
    engine = InterviewEngine(
        session_id="sess_task2_test",
        role="Customer Support",
        level="1-3 years",
        total_main_questions=6,
        settings=settings
    )

    planned_q3 = engine.main_questions[2]  # Planned Q3
    
    # 1. Ask Q3
    engine.record_asked_question(
        question_id="q_3",
        turn_id=5,
        text=f"Great. {planned_q3}",
        raw_question=planned_q3
    )

    # 2. Candidate is silent, system issues repeat prompt
    system_repeat = "I didn't catch that. Could you please repeat your answer?"
    engine.record_asked_question(
        question_id="q_3",
        turn_id=6,
        text=system_repeat
    )

    # Assert planned text was not overwritten in asked_main_questions
    assert engine.asked_main_questions[0]["text"] != system_repeat
    assert planned_q3 in engine.asked_main_questions[0]["text"]

    # 3. Candidate ends interview without answering.
    summary = engine.get_evaluated_turns_summary()
    q3_row = summary[0]  # First asked question in this test
    assert q3_row["question_id"] == "q_3"
    assert q3_row["question_text"] == planned_q3 or planned_q3 in q3_row["question_text"]
    assert "I didn't catch that" not in q3_row["question_text"]
    assert q3_row["status"] == "Not answered"
    assert q3_row["score_10"] == 0.0


def test_empty_transcript_not_counted_as_answered():
    """
    Test: An empty or noise-only STT transcript is NOT an answer.
    is_valid_candidate_answer must return False and answered_count must exclude it.
    """
    assert is_valid_candidate_answer("", "Scored") is False
    assert is_valid_candidate_answer("   ", "Scored") is False
    assert is_valid_candidate_answer("[No Speech Detected]", "Scored") is False
    assert is_valid_candidate_answer("[no speech detected]", "scored") is False
    assert is_valid_candidate_answer(".", "Scored") is False
    assert is_valid_candidate_answer("...", "Scored") is False
    assert is_valid_candidate_answer("[silent]", "Scored") is False
    assert is_valid_candidate_answer("[skipped]", "Scored") is False
    assert is_valid_candidate_answer("[Not answered]", "Not answered") is False
    assert is_valid_candidate_answer("[Not asked]", "Not asked") is False

    # Valid answer
    assert is_valid_candidate_answer("I calmly de-escalated the customer.", "Scored") is True


def test_ended_early_session_shows_not_asked_for_unreached_questions():
    """
    Test: When interview ends early (e.g. after Q3 of 6),
    questions the interview never reached show 'Not asked' and score 0.0.
    Questions that were asked but got no usable answer show 'Not answered' and score 0.0.
    """
    settings = load_settings()
    engine = InterviewEngine(
        session_id="sess_task2_ended_early",
        role="Customer Support",
        level="1-3 years",
        total_main_questions=6,
        settings=settings
    )

    # Q1: Asked & answered
    engine.record_asked_question("q_1", 1, engine.main_questions[0], engine.main_questions[0])
    engine.question_exchanges.append({
        "idx": 0,
        "question_id": "q_1",
        "main_answer": "I listen carefully and de-escalate the issue.",
        "score_10": 4.5,
        "status": "scored",
        "dimensions": {"relevance": 5.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 5.0}
    })

    # Q2: Asked & answered
    engine.record_asked_question("q_2", 3, engine.main_questions[1], engine.main_questions[1])
    engine.question_exchanges.append({
        "idx": 1,
        "question_id": "q_2",
        "main_answer": "Urgent tickets are prioritized based on SLA and client impact.",
        "score_10": 4.0,
        "status": "scored",
        "dimensions": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0}
    })

    # Q3: Asked, but candidate stayed silent (empty transcript)
    engine.record_asked_question("q_3", 5, engine.main_questions[2], engine.main_questions[2])
    # No exchange recorded, candidate ends interview

    summary = engine.get_evaluated_turns_summary()
    assert len(summary) == 6

    # Q1 & Q2: Scored
    assert summary[0]["status"] == "Scored"
    assert summary[0]["score_10"] == 4.5
    assert summary[1]["status"] == "Scored"
    assert summary[1]["score_10"] == 4.0

    # Q3: Not answered
    assert summary[2]["status"] == "Not answered"
    assert summary[2]["score_10"] == 0.0

    # Q4, Q5, Q6: Not asked
    for i in range(3, 6):
        assert summary[i]["status"] == "Not asked"
        assert summary[i]["score_10"] == 0.0


def test_header_table_and_footer_counts_are_equal():
    """
    Test: Header, table and footer counts must agree.
    In the benchmark session (6 planned, 3 asked, 2 answered, 2 scored, 1 unanswered, 3 unasked):
    - planned: 6
    - asked: 3
    - answered: 2
    - scored: 2
    - unscorable: 0
    Header, table rows, and footer explanation must all state 2 of 6 answered.
    """
    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_id": "q_1",
            "question_text": "Q1 text",
            "answer": "Candidate answer for Q1.",
            "score_10": 4.7,
            "status": "Scored",
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 4.0, "structure_and_clarity": 5.0, "professionalism": 5.0}
        },
        {
            "turn_order": 2,
            "question_number": 2,
            "question_id": "q_2",
            "question_text": "Q2 text",
            "answer": "Candidate answer for Q2.",
            "score_10": 3.8,
            "status": "Scored",
            "dimensions": {"relevance": 4.0, "depth_and_evidence": 3.0, "structure_and_clarity": 4.0, "professionalism": 4.0}
        },
        {
            "turn_order": 3,
            "question_number": 3,
            "question_id": "q_3",
            "question_text": "Q3 text",
            "answer": "",  # Empty
            "score_10": 0.0,
            "status": "Not answered",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 4,
            "question_number": 4,
            "question_id": "q_4",
            "question_text": "Q4 text",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 5,
            "question_number": 5,
            "question_id": "q_5",
            "question_text": "Q5 text",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 6,
            "question_number": 6,
            "question_id": "q_6",
            "question_text": "Q6 text",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    report = EvaluationReport(
        scores=ScoreBreakdown(overall=14.1),
        status="completed"
    )

    final_report = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    assert final_report.answered_count == 2
    assert final_report.scored_turns_count == 2
    assert final_report.unscored_turns_count == 0
    assert final_report.total_planned_questions == 6

    # Verify coverage summary string in header
    assert "2 of 6 answered" in final_report.coverage_summary
    assert "Score based on 2 of 2 candidate answers (0 unscored)" in final_report.coverage_summary

    # Verify markdown output
    md = format_session_markdown(
        session_id="sess_task2_counts",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=final_report,
        turns_summary=turns_summary
    )

    # Header check
    assert "2 of 6 answered" in md
    assert "2 scored" in md
    assert "Interview ended early after question 3" in md

    # Table check: 6 rows
    assert "| Q1 |" in md
    assert "| Q2 |" in md
    assert "| Q3 |" in md
    assert "| Q4 |" in md
    assert "| Q5 |" in md
    assert "| Q6 |" in md

    # Footer / explanation check
    assert "(based on 2 of 6 answered)" in md
