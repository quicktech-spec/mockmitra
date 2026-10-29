import pytest
from unittest.mock import MagicMock
from backend.config import load_settings
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import (
    InterviewEvaluator,
    EvaluationReport,
    ScoreBreakdown,
    _finalize_evaluation_report,
    verify_report_evidence,
    is_valid_candidate_answer
)
from backend.interview.reporter import format_session_markdown
from backend.interview.decision_engine import DecisionEngine


def test_addendum_item_a_repeat_prompt_does_not_overwrite_planned_question():
    """
    Test A: The planned question text must never be overwritten by a system utterance
    (such as 'I didn't catch that. Could you please repeat your answer?').
    After a repeat prompt, the report row for that question shows the original planned text.
    """
    settings = load_settings()
    engine = InterviewEngine(
        session_id="sess_test_a",
        role="Customer Support",
        level="1-3 years",
        total_main_questions=6,
        settings=settings
    )

    planned_q3 = "Describe a time you identified a recurring product bug or documentation gap based on customer tickets."
    # Question 3 is asked
    engine.record_asked_question(
        question_id="q_3",
        turn_id=6,
        text=f"Got it. {planned_q3}",
        raw_question=planned_q3
    )

    # Verify initial recording
    assert len(engine.asked_main_questions) == 1
    assert engine.asked_main_questions[0]["question_id"] == "q_3"
    assert planned_q3 in engine.asked_main_questions[0]["text"]

    # Candidate stays silent. Interviewer issues repeat prompt.
    system_repeat_prompt = "I didn't catch that. Could you please repeat your answer?"
    
    # Attempt to record the repeat prompt on q_3
    engine.record_asked_question(
        question_id="q_3",
        turn_id=7,
        text=system_repeat_prompt
    )

    # Check that planned question text was NOT overwritten
    assert engine.asked_main_questions[0]["text"] != system_repeat_prompt
    assert planned_q3 in engine.asked_main_questions[0]["text"]

    # Candidate ends interview without answering. Check evaluated turns summary.
    summary = engine.get_evaluated_turns_summary()
    q3_row = next(r for r in summary if r["question_number"] == 1 or r["question_id"] == "q_3")
    assert planned_q3 in q3_row["question_text"]
    assert "I didn't catch that" not in q3_row["question_text"]


def test_addendum_item_b_and_c_counts_and_labels_not_asked_vs_not_answered():
    """
    Test B & C:
    - An empty STT transcript is NOT an answer: answered_count must exclude it (e.g. 2 answered, not 3).
    - Questions never reached show 'Not asked'; asked but no answer show 'Not answered'. Both score 0.0.
    - Header, table and footer must agree.
    """
    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_id": "q_1",
            "question_text": "Walk me through how you de-escalate a frustrated customer.",
            "answer": "I ask them calmly what happened and apologize for the inconvenience.",
            "score_10": 4.7,
            "status": "Scored",
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 3.8, "structure_and_clarity": 5.0, "professionalism": 5.0}
        },
        {
            "turn_order": 2,
            "question_number": 2,
            "question_id": "q_2",
            "question_text": "How do you prioritize and triage urgent support tickets?",
            "answer": "Urgent tickets are urgent, so we focus on them first.",
            "score_10": 3.8,
            "status": "Scored",
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 2.5, "structure_and_clarity": 2.5, "professionalism": 5.0}
        },
        {
            "turn_order": 3,
            "question_number": 3,
            "question_id": "q_3",
            "question_text": "Describe a time you identified a recurring bug.",
            "answer": "",  # Empty STT transcript (silence)
            "score_10": 0.0,
            "status": "Not answered",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 4,
            "question_number": 4,
            "question_id": "q_4",
            "question_text": "How do you maintain CSAT and FCR targets?",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",  # Never reached
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 5,
            "question_number": 5,
            "question_id": "q_5",
            "question_text": "Share an example of a difficult policy enforcement conversation.",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",  # Never reached
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 6,
            "question_number": 6,
            "question_id": "q_6",
            "question_text": "When a customer reports an intermittent issue, what steps do you take?",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",  # Never reached
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    report = EvaluationReport(
        scores=ScoreBreakdown(overall=0.0),
        status="completed"
    )

    final_report = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    # Verification of Item B counts:
    # Exactly 2 answered questions (Q1 and Q2), NOT 3! Empty STT transcript on Q3 is excluded.
    assert final_report.answered_count == 2
    assert final_report.scored_turns_count == 2
    assert final_report.unscored_turns_count == 0
    assert final_report.total_planned_questions == 6
    assert final_report.answered_average_10 == 4.3 or final_report.answered_average_10 == 4.2

    # Verification of Item C labels:
    assert turns_summary[2]["status"] == "Not answered"
    assert turns_summary[2]["score_10"] == 0.0
    assert turns_summary[3]["status"] == "Not asked"
    assert turns_summary[3]["score_10"] == 0.0
    assert turns_summary[4]["status"] == "Not asked"
    assert turns_summary[5]["status"] == "Not asked"

    # Verification that header, table, and footer agree in formatted markdown
    md = format_session_markdown(
        session_id="sess_test_addendum",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=final_report,
        turns_summary=turns_summary
    )

    # Header / Executive summary check
    assert "2 of 6 answered" in md
    assert "Score based on 2 of 2 candidate answers (0 unscored)" in md

    # Table rows check
    assert "| Q1 | Walk me through how you de-escalate a frustrated customer. | Scored | 4.7/10 |" in md
    assert "| Q2 | How do you prioritize and triage urgent support tickets? | Scored | 3.8/10 |" in md
    assert "| Q3 | Describe a time you identified a recurring bug. | Not answered | 0.0/10 |" in md
    assert "| Q4 | How do you maintain CSAT and FCR targets? | Not asked | 0.0/10 |" in md
    assert "| Q5 | Share an example of a difficult policy enforcement conversation. | Not asked | 0.0/10 |" in md
    assert "| Q6 | When a customer reports an intermittent issue, what steps do you take? | Not asked | 0.0/10 |" in md

    # Calculation explanation agreement check
    assert "based on 2 of 6 answered" in md


def test_addendum_item_d_disclose_scoring_model_and_tied_thresholds():
    """
    Test D: Disclose the scoring model: if any exchange was scored by the fallback model
    (had_fallback true), show it in the report (e.g. 'Q1 scored by fallback model')
    and keep thresholds tied to the model.
    """
    settings = load_settings()
    decision_engine = DecisionEngine(settings=settings)

    # 1. Pinned model thresholds
    t_low_pinned, t_high_pinned = decision_engine.get_thresholds_for_model("qwen/qwen3.8-27b")
    assert t_low_pinned == 22.0
    assert t_high_pinned == 67.5

    # 2. Fallback model thresholds
    t_low_fb, t_high_fb = decision_engine.get_thresholds_for_model("gemini-3.5-flash-lite")
    assert t_low_fb == 29.4
    assert t_high_fb == 65.2

    # Verify decision engine applies fallback model thresholds when model_name is fallback
    dec_pinned = decision_engine.decide(
        dimension_scores={"relevance": 2.0, "depth_and_evidence": 2.0, "structure_and_clarity": 2.0, "professionalism": 2.0},
        turn_type="scorable",
        current_difficulty=2,
        current_followup_count=1,
        model_name="qwen/qwen3.8-27b"
    )
    # Score 2.0 on 1-5 scale -> 25.0 / 100.
    # Against pinned (T_low = 22.0): 25.0 > 22.0 -> band is MID!
    assert dec_pinned.score_100 == 25.0
    assert dec_pinned.band == "MID"

    dec_fb = decision_engine.decide(
        dimension_scores={"relevance": 2.0, "depth_and_evidence": 2.0, "structure_and_clarity": 2.0, "professionalism": 2.0},
        turn_type="scorable",
        current_difficulty=2,
        current_followup_count=1,
        model_name="gemini-3.5-flash-lite"
    )
    # Score 25.0 / 100 against fallback (T_low = 29.4): 25.0 <= 29.4 -> band is LOW!
    assert dec_fb.score_100 == 25.0
    assert dec_fb.band == "LOW"

    # Verify report discloses fallback model
    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_id": "q_1",
            "question_text": "Walk me through how you de-escalate a frustrated customer.",
            "answer": "I listen carefully and provide solutions.",
            "score_10": 4.5,
            "status": "Scored",
            "had_fallback": True,
            "model_used": "gemini-3.5-flash-lite"
        }
    ]
    report = EvaluationReport(
        scores=ScoreBreakdown(overall=45.0),
        status="completed"
    )
    final_report = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=1
    )
    md = format_session_markdown(
        session_id="sess_fb_test",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=final_report,
        turns_summary=turns_summary
    )

    assert "scored by fallback model" in md
    assert "gemini-3.5-flash-lite" in md


def test_addendum_item_f_grounding_prevents_leak_from_unanswered_question():
    """
    Test F: Every strength, improvement, and coaching point must be derived from answered
    transcripts only, never from unanswered or unasked questions.
    Q3 improvement ('recurring issues, cross-functional teams') must be filtered out if Q3 was unanswered.
    Must produce >= 3 strengths when transcripts support them, and non-empty language coaching.
    """
    candidate_turns = [
        "So the very first thing that I did with them is I asked them very calmly how the issue is happening.",
        "In that case, I would ask them to wait for a few seconds while I check the logs.",
        "Urgent support is urgent support. We have to focus on them very first, after which I will focus on the second one.",
        "If that's the scenario, then we have to focus on that one also because key enterprise clients are key enterprise clients."
    ]

    unanswered_q3 = "Describe a time you identified a recurring product bug or documentation gap based on customer tickets and collaborated with the product team to resolve it."
    unasked_questions = [
        unanswered_q3,
        "How do you consistently maintain high Customer Satisfaction (CSAT) and First Contact Resolution (FCR) rates?",
        "Share an example of a difficult customer conversation where you had to enforce company policy."
    ]

    # Report initially returned an improvement referencing the unanswered Q3 topic
    report = EvaluationReport(
        scores=ScoreBreakdown(overall=35.0),
        strengths=[
            "Demonstrated active listening and empathy when de-escalating customer conflicts."
        ],
        improvements=[
            "Prepare concrete examples of past achievements, such as identifying recurring issues or collaborating with cross-functional teams, to answer behavioral questions with specific details.",
            "Incorporate quantitative metrics when explaining ticket prioritization and resolution workflows."
        ],
        language_coaching=[]
    )

    verified_report = verify_report_evidence(
        report=report,
        candidate_turns=candidate_turns,
        unanswered_or_unasked_questions=unasked_questions
    )

    # 1. Leaked improvement about recurring issues / collaborating with cross-functional teams was filtered
    for imp in verified_report.improvements:
        assert "recurring issues" not in imp
        assert "cross-functional teams" not in imp

    # 2. Must produce >= 3 strengths
    assert len(verified_report.strengths) >= 3

    # 3. Must produce non-empty language coaching
    assert len(verified_report.language_coaching) >= 1
