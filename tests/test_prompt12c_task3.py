import pytest
from backend.interview.evaluator import ScoreBreakdown, EvaluationReport, _finalize_evaluation_report
from backend.interview.reporter import format_session_markdown

def test_unscorable_row_score_is_dash_not_zero():
    turns_summary = [
        {
            "question_number": 1,
            "question_text": "Walk me through customer de-escalation.",
            "status": "Scored",
            "score_10": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0},
            "answer": "Active listening and ownership."
        },
        {
            "question_number": 2,
            "question_text": "Describe resolving an SLA breach.",
            "status": "Answer recorded - scoring unavailable",
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0},
            "answer": "Notified stakeholders."
        }
    ]
    sb = ScoreBreakdown(relevance=8.0, depth_and_evidence=8.0, structure_and_clarity=8.0, professionalism=8.0, overall=80.0)
    report = EvaluationReport(
        scores=sb,
        status="completed",
        strengths=["Clear ownership"],
        improvements=["Add data points"],
        weakest_question="None",
        candidate_original_answer="None",
        rewritten_better_answer="None",
        language_coaching=[],
        turns_summary=turns_summary
    )
    finalized = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=1
    )
    md = format_session_markdown(
        session_id="test_unscorable_dash",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=finalized,
        turns_summary=turns_summary
    )

    # Must be "-" never "0.0/10"
    assert "| Q2 | Describe resolving an SLA breach. | Answer recorded - scoring unavailable | - |" in md
    assert "0.0/10" not in md.split("Describe resolving an SLA breach.")[1].split("\n")[0]


def test_dimension_cards_and_headline_use_same_denominator():
    # 4 questions planned: 2 scored (8.0 and 7.0), 1 unscorable, 1 unanswered (0.0)
    turns_summary = [
        {
            "question_number": 1,
            "question_text": "Q1",
            "status": "Scored",
            "score_10": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0},
            "answer": "Ans 1"
        },
        {
            "question_number": 2,
            "question_text": "Q2",
            "status": "Scored",
            "score_10": 7.0,
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.0, "professionalism": 7.0},
            "answer": "Ans 2"
        },
        {
            "question_number": 3,
            "question_text": "Q3",
            "status": "Answer recorded - scoring unavailable",
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0},
            "answer": "Ans 3"
        },
        {
            "question_number": 4,
            "question_text": "Q4",
            "status": "Not answered",
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0},
            "answer": ""
        }
    ]
    sb = ScoreBreakdown(relevance=7.5, depth_and_evidence=7.5, structure_and_clarity=7.5, professionalism=7.5, overall=50.0)
    report = EvaluationReport(
        scores=sb,
        status="completed",
        strengths=["Good"],
        improvements=["Better"],
        weakest_question="Q1",
        candidate_original_answer="Ans 1",
        rewritten_better_answer="STAR",
        language_coaching=[],
        turns_summary=turns_summary
    )
    finalized = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )
    # Total scorable questions = 3 (Q1, Q2, Q4; Q3 excluded as unscorable provider failure)
    # Sum scores = 8.0 + 7.0 = 15.0
    # Headline = 15.0 / (3 * 10) * 100 = 50.0
    # Top dimensions: dim_sums = 15.0. Divided by 3 = 5.0 (SAME denominator as headline!)
    assert finalized.scores_10["relevance"] == 5.0
    assert finalized.scores_10["depth_and_evidence"] == 5.0
    assert finalized.scores_10["structure_and_clarity"] == 5.0
    assert finalized.scores_10["professionalism"] == 5.0
    assert finalized.scores.overall == 50.0

    md = format_session_markdown(
        session_id="test_same_denom",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=finalized,
        turns_summary=turns_summary
    )
    assert "**50.0/100.0**" in md
    assert "across all 3 scorable questions" in md


def test_no_weight_column_in_executive_summary():
    sb = ScoreBreakdown(relevance=7.0, depth_and_evidence=7.0, structure_and_clarity=7.0, professionalism=7.0, overall=70.0)
    report = EvaluationReport(
        scores=sb,
        status="completed",
        strengths=["Strong"],
        improvements=["Improve"],
        weakest_question="None",
        candidate_original_answer="None",
        rewritten_better_answer="None",
        language_coaching=[],
        turns_summary=[]
    )
    report.scores_10 = {"relevance": 7.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.0, "professionalism": 7.0}
    md = format_session_markdown(
        session_id="test_no_weight_col",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=report,
        turns_summary=[]
    )
    # Executive summary table must not display fake 30%/20% weights column
    assert "Weight" not in md.split("## 1. Executive Summary & Scores")[1].split("## 2. Key Content Strengths")[0]
    assert "30%" not in md.split("## 1. Executive Summary & Scores")[1].split("## 2. Key Content Strengths")[0]
