import os
import sys
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from backend.interview.evaluator import EvaluationReport

def get_reports_dir() -> str:
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    rep_dir = os.path.join(base_dir, "reports")
    os.makedirs(rep_dir, exist_ok=True)
    return rep_dir

def format_session_markdown(
    session_id: str,
    role: str,
    level: str,
    language: str,
    report: EvaluationReport,
    turns_summary: Optional[List[Dict[str, Any]]] = None,
    difficulty_mode: Optional[str] = None
) -> str:
    """Formats an exhaustive, elegant Markdown session report."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    overall_score = report.scores.overall if report.scores.overall is not None else 0.0
    scores_10 = getattr(report, "scores_10", {}) or {}
    explanation = getattr(report, "calculation_explanation", "")
    answered_avg = getattr(report, "answered_average_10", 0.0) or 0.0
    answered_cnt = getattr(report, "answered_count", 0) or 0
    scored_cnt = getattr(report, "scored_turns_count", 0) or 0
    total_q = getattr(report, "total_planned_questions", 0) or 0
    summary_rows = getattr(report, "turns_summary", []) or turns_summary or []

    is_early_exit = any(str(r.get("status", "")).lower() == "not asked" for r in summary_rows)
    asked_count = len([r for r in summary_rows if str(r.get("status", "")).lower() != "not asked"])
    early_exit_md = f"\n**Notice:** Interview ended early after question {asked_count}  " if is_early_exit else ""

    is_prov = any("scoring unavailable" in str(r.get("status", "")).lower() for r in summary_rows)
    status_label = "Provisional" if is_prov else report.status.capitalize()

    prov_count = sum(1 for r in summary_rows if "scoring unavailable" in str(r.get("status", "")).lower())
    if prov_count > 0:
        status_display = f"{status_label.upper()} (**{status_label}**) ({prov_count} answer recorded - scoring unavailable)"
    else:
        status_display = f"{status_label.upper()} (**{status_label}**)"

    diff_mode = getattr(report, "difficulty_mode", None) or difficulty_mode or "adaptive"
    diff_mode_display = str(diff_mode).strip().capitalize()

    if str(diff_mode).strip().lower() in ("easy", "medium", "hard"):
        import re
        explanation = re.sub(r"\s*Note:\s*Live difficulty band[^\n.]*\.?", "", explanation).strip()
        explanation = re.sub(r"\s*Difficulty adaptation[^\n.]*\.?", "", explanation, flags=re.IGNORECASE).strip()

    md = f"""# Interview Assessment Report: {session_id}

**Target Role:** {role}  
**Seniority Level:** {level}  
**Difficulty mode:** {diff_mode_display}  
**Language:** {language}  
**Generated At:** {now_str}  
**Coverage:** {report.coverage_summary}  
**Status:** {status_display}  {early_exit_md}

---

## 1. Executive Summary & Scores

| Evaluation Dimension | Score (0-10) |
|:---------------------|:-----------:|
| **Relevance** | {scores_10.get('relevance', 0.0):.1f}/10 |
| **Depth & Evidence** | {scores_10.get('depth_and_evidence', 0.0):.1f}/10 |
| **Structure & Clarity** | {scores_10.get('structure_and_clarity', 0.0):.1f}/10 |
| **Professionalism** | {scores_10.get('professionalism', 0.0):.1f}/10 |
| **OVERALL COMPOSITE** | **{overall_score:.1f}/100.0** |

**Average on answered questions only:** {answered_avg:.1f}/10 ({answered_cnt} of {total_q} answered, {scored_cnt} scored)

### How this score was calculated:
{explanation or f"Overall Score = (Sum of question scores) / ({total_q} * 10) * 100 = {overall_score:.1f}/100"}

---

## 2. Key Content Strengths
"""
    if report.strengths:
        for s in report.strengths:
            md += f"- {s}\n"
    else:
        md += "- Strong communication fundamentals and active engagement throughout the interview.\n"

    md += "\n---\n\n## 3. Targeted Areas for Improvement\n"
    if report.improvements:
        for imp in report.improvements:
            md += f"- {imp}\n"
    else:
        md += "- Continue incorporating specific quantitative metrics and production impact numbers into STAR stories.\n"

    md += "\n---\n\n## 4. Language & Communication Coaching\n"
    coaching_items = getattr(report, "language_coaching", None) or []
    if coaching_items:
        for coach in coaching_items[:3]:
            md += f"- {coach}\n"
    else:
        md += "- Maintain consistent answer pacing and highlight key technical actions before concluding.\n"

    md += "\n---\n\n## 5. Exemplary Rewritten STAR Answer\n"
    if (
        not getattr(report, "weakest_question", None)
        or report.weakest_question in ("N/A", "None", "")
        or not getattr(report, "candidate_original_answer", None)
        or report.candidate_original_answer in ("N/A", "None", "")
    ):
        md += "*No scored answers available for exemplary rewrite.*\n"
    else:
        md += f"**Weakest Question Addressed:** {report.weakest_question}\n\n"
        md += f"**Candidate's Spoken Answer:**\n> {report.candidate_original_answer}\n\n"
        md += f"**Recommended High-Impact STAR Response:**\n> {report.rewritten_better_answer}\n"

    if summary_rows:
        md += "\n---\n\n## 6. Per-Question Detailed Breakdown (All Planned Questions)\n\n"
        if is_early_exit:
            md += f"*Interview ended early after question {asked_count}*\n\n"
        md += "| Question # | Question Text | Status | Score (0-10) |\n"
        md += "|:----------:|:--------------|:------:|:------------:|\n"
        fallback_notes = []
        for row in summary_rows:
            q_num = row.get("question_number", "-")
            q_txt = row.get("question_text", "").replace("|", "/")[:100]
            st = row.get("status", "Not answered")
            sc = row.get("score_10", 0.0)
            had_fb = bool(row.get("had_fallback", False))
            fb_model = row.get("model_used") or "gemini-3.5-flash-lite"
            if had_fb:
                fallback_notes.append(f"- **Q{q_num} scored by fallback model ({fb_model})**")
                if "scored" in st.lower():
                    st = f"Scored (fallback: {fb_model})"
            if "scoring unavailable" in st.lower():
                score_str = "-"
            else:
                score_str = f"{sc:.1f}/10"
            md += f"| Q{q_num} | {q_txt} | {st} | {score_str} |\n"

        if fallback_notes:
            md += "\n### Scoring Model Disclosures\n"
            for fn in fallback_notes:
                md += f"{fn}\n"

    from backend.interview.roles import resolve_role
    role_info = resolve_role(role)
    is_draft = getattr(report, "is_draft_bank", False) or (getattr(role_info, "is_draft", False) if role_info else False)
    bank_src = getattr(report, "bank_source", getattr(role_info, "bank_file", None))

    md += "\n---\n\n"
    if bank_src:
        md += f"**Question Bank Source:** `{bank_src}`  \n"
    has_personalised = any(bool(r.get("is_personalised", False) or r.get("source") == "personalised") for r in summary_rows)
    if has_personalised:
        md += "*Note: This interview included personalised questions tailored to your profile.*  \n"
    if is_draft:
        md += "*Note: This interview used a draft question bank (beta) that has not yet undergone human review.*  \n"
    md += f"*Report generated: {now_str}*\n"

    return md

def save_session_report(
    session_id: str,
    role: str,
    level: str,
    language: str,
    report: EvaluationReport,
    turns_summary: Optional[List[Dict[str, Any]]] = None,
    difficulty_mode: Optional[str] = None
) -> str:
    """Saves the session markdown file to reports/session_<id>.md."""
    rep_dir = get_reports_dir()
    filepath = os.path.join(rep_dir, f"session_{session_id}.md")
    content = format_session_markdown(session_id, role, level, language, report, turns_summary, difficulty_mode=difficulty_mode)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath

def print_console_report(session_id: str, role: str, level: str, report: EvaluationReport):
    """Prints a structured, readable report to the console."""
    ov = report.scores.overall if report.scores.overall is not None else 0.0
    scores_10 = getattr(report, "scores_10", {}) or {}
    print("\n" + "=" * 80)
    print(f"INTERVIEW EVALUATION REPORT: {session_id}")
    print(f"Role: {role} | Seniority: {level} | Status: {report.status.upper()}")
    print("=" * 80)
    print(f"OVERALL COMPOSITE SCORE: {ov:.1f} / 100.0")
    print("-" * 80)
    print("DIMENSION SCORES (0.0 to 10.0 scale):")
    print(f"  • Relevance:             {scores_10.get('relevance', 0.0):.1f} / 10")
    print(f"  • Depth & Evidence:      {scores_10.get('depth_and_evidence', 0.0):.1f} / 10")
    print(f"  • Structure & Clarity:   {scores_10.get('structure_and_clarity', 0.0):.1f} / 10")
    print(f"  • Professionalism:       {scores_10.get('professionalism', 0.0):.1f} / 10")
    print("-" * 80)
    print("KEY STRENGTHS:")
    for s in report.strengths:
        print(f"  [+] {s}")
    print("-" * 80)
    print("AREAS FOR IMPROVEMENT:")
    for imp in report.improvements:
        print(f"  [-] {imp}")
    print("-" * 80)
    print("REWRITTEN BETTER STAR RESPONSE:")
    print(f"  Question: {report.weakest_question}")
    print(f"  Exemplary Model Answer: {report.rewritten_better_answer}")
    print("=" * 80 + "\n")
