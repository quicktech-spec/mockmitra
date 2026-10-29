import pytest
from backend.interview.evaluator import _finalize_evaluation_report, EvaluationReport, ScoreBreakdown
from backend.interview.roles import get_role_registry, resolve_role, get_supported_roles
from backend.interview.reporter import format_session_markdown


def test_fallback_wording_all_fallback_vs_mixed():
    """
    Prompt 12B Addendum Item 3:
    Report wording: 'scored with a fallback model' when every exchange used the fallback,
    'scored partly with a fallback model' only when mixed.
    """
    sb = ScoreBreakdown(relevance=4.0, depth_and_evidence=4.0, structure_and_clarity=4.0, professionalism=4.0, overall=75.0)

    # 1. All exchanges used fallback
    turns_all_fallback = [
        {
            "turn_order": 1,
            "status": "Scored",
            "score_10": 7.5,
            "dimensions": {"relevance": 7.5, "depth_and_evidence": 7.5, "structure_and_clarity": 7.5, "professionalism": 7.5},
            "model_used": "gemini-3.5-flash-lite",
            "had_fallback": True
        },
        {
            "turn_order": 2,
            "status": "Scored",
            "score_10": 7.5,
            "dimensions": {"relevance": 7.5, "depth_and_evidence": 7.5, "structure_and_clarity": 7.5, "professionalism": 7.5},
            "model_used": "gemini-3.5-flash-lite",
            "had_fallback": True
        }
    ]

    base_rep1 = EvaluationReport(scores=sb, unscored_turns_count=0, scored_turns_count=2, turns_summary=turns_all_fallback)
    final_rep1 = _finalize_evaluation_report(base_rep1, turns_all_fallback, role="Customer Support", scored_turns_count=2)

    assert "scored with a fallback model" in final_rep1.coverage_summary
    assert "scored partly with a fallback model" not in final_rep1.coverage_summary

    # 2. Mixed: some fallback, some primary
    turns_mixed = [
        {
            "turn_order": 1,
            "status": "Scored",
            "score_10": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0},
            "model_used": "qwen/qwen3.8-27b",
            "had_fallback": False
        },
        {
            "turn_order": 2,
            "status": "Scored",
            "score_10": 7.0,
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.0, "professionalism": 7.0},
            "model_used": "gemini-3.5-flash-lite",
            "had_fallback": True
        }
    ]

    base_rep2 = EvaluationReport(scores=sb, unscored_turns_count=0, scored_turns_count=2, turns_summary=turns_mixed)
    final_rep2 = _finalize_evaluation_report(base_rep2, turns_mixed, role="Customer Support", scored_turns_count=2)

    assert "scored partly with a fallback model" in final_rep2.coverage_summary
    assert "scored with a fallback model" not in final_rep2.coverage_summary.replace("scored partly with a fallback model", "")


def test_draft_banks_status_and_role_registry():
    """
    Prompt 12B Addendum Item 5:
    Bank PO, Staff Nurse and Teacher banks must have status: draft and is_draft: True.
    Customer Support, Sales Executive, Software Developer have status: production and is_draft: False.
    """
    reg = get_role_registry()
    draft_roles = ["bank_po", "staff_nurse", "teacher"]
    prod_roles = ["customer_support", "sales_executive", "software_developer"]

    for r_id in draft_roles:
        r_info = reg.get(r_id)
        assert r_info is not None, f"Role {r_id} not found in registry"
        assert r_info.status == "draft", f"Role {r_id} expected status 'draft', got '{r_info.status}'"
        assert r_info.is_draft is True, f"Role {r_id} expected is_draft True"

    for r_id in prod_roles:
        r_info = reg.get(r_id)
        assert r_info is not None, f"Role {r_id} not found in registry"
        assert r_info.status == "production", f"Role {r_id} expected status 'production', got '{r_info.status}'"
        assert r_info.is_draft is False, f"Role {r_id} expected is_draft False"


def test_report_footer_draft_bank_notice():
    """
    Prompt 12B Addendum Item 5:
    Add a line in the report footer when a draft bank was used.
    """
    sb = ScoreBreakdown(relevance=4.0, depth_and_evidence=4.0, structure_and_clarity=4.0, professionalism=4.0, overall=75.0)
    rep = EvaluationReport(scores=sb, weakest_question="Question 1")

    # 1. Draft bank report (e.g. Bank PO)
    md_draft = format_session_markdown(
        session_id="test_draft",
        role="Bank PO",
        level="1-3 years",
        language="English",
        report=rep
    )
    assert "*Note: This interview used a draft question bank (beta) that has not yet undergone human review.*" in md_draft
    assert "**Question Bank Source:** `bank_po.yaml`" in md_draft

    # 2. Production bank report (e.g. Customer Support)
    md_prod = format_session_markdown(
        session_id="test_prod",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=rep
    )
    assert "draft question bank (beta)" not in md_prod
    assert "**Question Bank Source:** `customer_support.yaml`" in md_prod
