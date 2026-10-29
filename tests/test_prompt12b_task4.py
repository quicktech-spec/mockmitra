import pytest
from backend.interview.evaluator import (
    EvaluationReport,
    ScoreBreakdown,
    verify_report_evidence,
    _finalize_evaluation_report,
    truncate_quote,
    generate_deterministic_coaching
)
from backend.interview.reporter import format_session_markdown


def test_fallback_disclosure_appears():
    """
    Test: If any exchange was scored by the fallback model (had_fallback true),
    disclose it in the report (e.g. 'Q1 scored by fallback model') and tie thresholds.
    """
    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_id": "q_1",
            "question_text": "How do you de-escalate an upset customer?",
            "answer": "I listen carefully and offer practical solutions.",
            "score_10": 4.5,
            "status": "Scored",
            "had_fallback": True,
            "model_used": "gemini-3.5-flash-lite",
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 5.0}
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
        session_id="sess_task4_fb",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=final_report,
        turns_summary=turns_summary
    )

    assert "scored by fallback model" in md
    assert "gemini-3.5-flash-lite" in md


def test_point_sourced_from_unanswered_question_is_rejected():
    """
    Test: A strength/improvement/coaching point sourced from an unanswered or unasked question
    (such as recurring issues / cross-functional collaboration from unanswered Q3) is rejected.
    """
    candidate_turns = [
        "I asked the customer calmly what happened and investigated their account history.",
        "For urgent tickets, I prioritize based on severity and enterprise client impact."
    ]

    unanswered_q3 = (
        "Describe a time you identified a recurring product bug or documentation gap "
        "based on customer tickets and collaborated with the product team to resolve it."
    )

    report = EvaluationReport(
        scores=ScoreBreakdown(overall=35.0),
        strengths=["Demonstrated active listening and calm empathy."],
        improvements=[
            "Prepare concrete examples of past achievements, such as identifying recurring issues or collaborating with cross-functional teams.",
            "Quantify ticket resolution metrics."
        ],
        language_coaching=[]
    )

    verified = verify_report_evidence(
        report=report,
        candidate_turns=candidate_turns,
        unanswered_or_unasked_questions=[unanswered_q3]
    )

    for imp in verified.improvements:
        assert "recurring" not in imp.lower()
        assert "cross-functional" not in imp.lower()


def test_phrase_absent_from_transcript_is_removed():
    """
    Test: If a strength or improvement quotes a phrase that does not exist in the candidate's transcripts,
    the fabricated phrase is removed.
    """
    candidate_turns = [
        "I calmly apologized and reviewed their order details to provide a partial refund."
    ]

    report = EvaluationReport(
        scores=ScoreBreakdown(overall=40.0),
        strengths=[
            "Demonstrated strong de-escalation by stating \"I immediately rebuilt the entire billing database\" during the conversation."
        ],
        improvements=[
            "Avoid promising \"unlimited compensation vouchers without manager approval\" when resolving complaints."
        ],
        language_coaching=[]
    )

    verified = verify_report_evidence(
        report=report,
        candidate_turns=candidate_turns
    )

    # Fabricated quotes absent from transcripts are removed
    assert "I immediately rebuilt the entire billing database" not in verified.strengths[0]
    assert "unlimited compensation vouchers without manager approval" not in verified.improvements[0]


def test_empty_coaching_input_yields_non_empty_deterministic_coaching():
    """
    Test: Language coaching must never be empty. If model returns nothing,
    generate deterministic coaching from the transcripts (fillers, repetition, pacing)
    and state what it is based on.
    """
    candidate_turns = [
        "Um, like, I actually, you know, checked the tickets and, like, called the user back.",
        "Actually, like, the customer was, um, really upset about the delay."
    ]

    report = EvaluationReport(
        scores=ScoreBreakdown(overall=30.0),
        strengths=["Demonstrated practical engagement."],
        improvements=["Expand on technical troubleshooting steps."],
        language_coaching=[]  # Empty model input
    )

    verified = verify_report_evidence(
        report=report,
        candidate_turns=candidate_turns
    )

    assert len(verified.language_coaching) >= 1
    coaching_text = " ".join(verified.language_coaching)
    # States what it is based on
    assert "deterministic analysis based on candidate transcripts" in coaching_text
    # Detected fillers (um, like, actually)
    assert "filler" in coaching_text.lower()


def test_quote_cut_at_150_chars_ends_on_boundary():
    """
    Test: Evidence quotes end on a word or sentence boundary, never mid-word, with an ellipsis if cut.
    """
    full_sentence = (
        "We analyzed the root cause of the microservice latency spike and resolved the PostgreSQL "
        "indexing bottleneck which immediately brought query response times down by fifty percent."
    )
    assert len(full_sentence) > 150

    truncated = truncate_quote(full_sentence, max_chars=150)
    assert len(truncated) <= 153  # Up to 150 chars + "..."
    assert truncated.endswith("...")
    
    # Check that it did NOT cut mid-word (the word before ... is a complete word)
    before_ellipsis = truncated[:-3].strip()
    last_word = before_ellipsis.split()[-1]
    # Check last_word is a whole word from the original text
    assert last_word in full_sentence.split()


def test_headline_arithmetic_14_1_case():
    """
    Test: 14.1 headline case:
    Using unrounded question scores and rounding once at the end:
    (4.6875 + 3.75) over 6 questions gives 14.1 / 100.
    (Sum = 8.4375; 8.4375 / 60 * 100 = 14.0625 -> rounds to 14.1).
    (If rounded 4.7 + 3.8 was summed = 8.5 / 60 * 100 = 14.166... = 14.2, which would fail!).
    Rule must also be stated in 'How this score was calculated' box.
    """
    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_id": "q_1",
            "question_text": "Walk me through how you de-escalate an upset customer.",
            "answer": "Detailed answer 1",
            "score_10": 4.7,  # Display score rounded to 1 decimal
            "status": "Scored",
            "dimensions": {
                "relevance": 5.0,
                "depth_and_evidence": 3.75,
                "structure_and_clarity": 5.0,
                "professionalism": 5.0
            }  # Mean = (5.0 + 3.75 + 5.0 + 5.0) / 4 = 4.6875 unrounded!
        },
        {
            "turn_order": 2,
            "question_number": 2,
            "question_id": "q_2",
            "question_text": "How do you prioritize tickets during an outage?",
            "answer": "Detailed answer 2",
            "score_10": 3.8,  # Display score rounded to 1 decimal
            "status": "Scored",
            "dimensions": {
                "relevance": 5.0,
                "depth_and_evidence": 2.5,
                "structure_and_clarity": 2.5,
                "professionalism": 5.0
            }  # Mean = (5.0 + 2.5 + 2.5 + 5.0) / 4 = 3.75 unrounded!
        },
        {
            "turn_order": 3,
            "question_number": 3,
            "question_id": "q_3",
            "question_text": "Describe a recurring bug resolution.",
            "answer": "",
            "score_10": 0.0,
            "status": "Not answered",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 4,
            "question_number": 4,
            "question_id": "q_4",
            "question_text": "Planned question 4",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 5,
            "question_number": 5,
            "question_id": "q_5",
            "question_text": "Planned question 5",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 6,
            "question_number": 6,
            "question_id": "q_6",
            "question_text": "Planned question 6",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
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

    # Unrounded arithmetic gives 14.1 exactly!
    assert final_report.scores.overall == 14.1

    # Rule stated in calculation explanation
    assert "Headline arithmetic rule: uses unrounded question scores and rounds once at the end" in final_report.calculation_explanation
    assert "Live difficulty band is driven by the light per-answer score" in final_report.calculation_explanation
