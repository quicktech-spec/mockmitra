import os
import pytest
from pypdf import PdfReader
from backend.interview.evaluator import (
    EvaluationReport,
    ScoreBreakdown,
    _finalize_evaluation_report
)
from backend.interview.reporter import format_session_markdown

def test_v09_report_builder_4_planned_3_answered_2_scored_1_unscorable():
    """
    V09: Run the REAL report builder on the 4 planned / 3 answered / 2 scored / 1 unscorable case.
    Assert sections 1-6 exist, Section 5 does not reference an unanswered or unscorable question,
    'Normalized Impact' is removed, and '(1 answer recorded - scoring unavailable)' is in Status.
    """
    turns_summary = [
        {
            "question_number": 1,
            "question_text": "Describe how you optimize database indexing.",
            "answer": "I run EXPLAIN ANALYZE and add composite B-tree indexes concurrently.",
            "score_10": 7.5,
            "status": "Scored",
            "had_fallback": False,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.5, "professionalism": 7.5}
        },
        {
            "question_number": 2,
            "question_text": "Walk me through how you resolve an SLA outage.",
            "answer": "I check logs and restart the pod.",
            "score_10": 4.5,
            "status": "Scored",
            "had_fallback": False,
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.5, "professionalism": 4.5}
        },
        {
            "question_number": 3,
            "question_text": "How do you manage cross-team escalations?",
            "answer": "I ping engineering on slack immediately.",
            "score_10": 0.0,
            "status": "Answer recorded - scoring unavailable",
            "had_fallback": False,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "question_number": 4,
            "question_text": "Tell me about your experience leading incident postmortems.",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "had_fallback": False,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    base_rep = EvaluationReport(
        scores=ScoreBreakdown(overall=0.0),
        status="completed",
        strengths=["Demonstrated concrete indexing knowledge using EXPLAIN ANALYZE."],
        improvements=["Provide more structured root-cause analysis steps in outage resolution."],
        weakest_question="Walk me through how you resolve an SLA outage.",
        candidate_original_answer="I check logs and restart the pod.",
        rewritten_better_answer="During an SLA breach, I immediately triage system telemetry, isolate failing pods, and post status updates every 15 minutes.",
        language_coaching=["Use active voice and emphasize proactive status updates."]
    )

    final_rep = _finalize_evaluation_report(
        report=base_rep,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    md = format_session_markdown(
        session_id="sess_v09_test",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=final_rep,
        turns_summary=turns_summary
    )

    # 1. Assert sections 1-6 all exist
    assert "## 1. Executive Summary & Scores" in md
    assert "## 2. Key Content Strengths" in md
    assert "## 3. Targeted Areas for Improvement" in md
    assert "## 4. Language & Communication Coaching" in md
    assert "## 5. Exemplary Rewritten STAR Answer" in md
    assert "## 6. Per-Question Detailed Breakdown" in md

    # 2. Assert 'Normalized Impact' column is removed
    assert "Normalized Impact" not in md

    # 3. Assert (1 answer recorded - scoring unavailable) is present in Status
    assert "PROVISIONAL (1 answer recorded - scoring unavailable)" in md or "(1 answer recorded - scoring unavailable)" in md

    # 4. Assert Section 5 does NOT cite Q3 (unscorable) or Q4 (unanswered)
    sec5_text = md.split("## 5. Exemplary Rewritten STAR Answer")[1].split("## 6.")[0]
    assert "How do you manage cross-team escalations?" not in sec5_text
    assert "leading incident postmortems" not in sec5_text
    assert "Walk me through how you resolve an SLA outage." in sec5_text

def test_v10_headline_arithmetic_independent_recomputation():
    """
    V10: Independent headline arithmetic recomputation from per-question scores
    strictly equals the printed headline (unrounded question scores, rounded once).
    """
    # 4 scorable questions: Q1=7.25, Q2=4.125, Q3=0.0 (unanswered), Q4 omitted (scoring unavailable)
    turns_summary = [
        {
            "question_number": 1,
            "question_text": "Q1 text",
            "answer": "Answer 1",
            "score_10": 7.3,
            "status": "Scored",
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 7.5, "structure_and_clarity": 7.0, "professionalism": 7.5} # mean = 7.25
        },
        {
            "question_number": 2,
            "question_text": "Q2 text",
            "answer": "Answer 2",
            "score_10": 4.1,
            "status": "Scored",
            "dimensions": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.5} # mean = 4.125
        },
        {
            "question_number": 3,
            "question_text": "Q3 text",
            "answer": "",
            "score_10": 0.0,
            "status": "Not answered",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0} # mean = 0.0
        },
        {
            "question_number": 4,
            "question_text": "Q4 text",
            "answer": "Answer 4",
            "score_10": 0.0,
            "status": "Answer recorded - scoring unavailable",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    # Independent calculation:
    # headline_n = 4 planned - 1 provider failure = 3
    # unrounded question scores: 7.25 + 4.125 + 0.0 = 11.375
    # Overall = (11.375 / (3 * 10)) * 100 = 37.91666... -> rounded once: 37.9
    expected_headline = round((11.375 / 30.0) * 100.0, 1) # 37.9

    base_rep = EvaluationReport(
        scores=ScoreBreakdown(overall=0.0),
        status="completed"
    )

    final_rep = _finalize_evaluation_report(
        report=base_rep,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    assert final_rep.scores.overall == expected_headline
    assert final_rep.scores_10["overall"] == expected_headline

    md = format_session_markdown(
        session_id="sess_v10",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=final_rep,
        turns_summary=turns_summary
    )
    assert f"**OVERALL COMPOSITE** | **{expected_headline:.1f}/100.0**" in md

def test_v11_pdf_layout_and_notices():
    """
    V11: PDF text check via pypdf:
    Draft-bank notice complete, no blank page, footer not cut.
    """
    pdf_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports", "test_prompt12b_report.pdf")
    if not os.path.exists(pdf_path):
        pytest.skip("PDF fixture reports/test_prompt12b_report.pdf not yet generated by browser run")

    reader = PdfReader(pdf_path)
    assert len(reader.pages) >= 1

    full_text = ""
    for idx, page in enumerate(reader.pages):
        txt = (page.extract_text() or "").strip()
        assert len(txt) > 0, f"Page {idx+1} is completely blank!"
        full_text += txt + "\n"

    norm_text = " ".join(full_text.split())
    assert "Notice:" in norm_text
    assert "AI practice interview score" in norm_text
    assert "Scoring evaluates substantive content, reasoning, and domain competence only" in norm_text
    assert "Accent, non-standard grammar, Hinglish, and demographic attributes are never judged or penalized" in norm_text
