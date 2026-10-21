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
    turns_summary: Optional[List[Dict[str, Any]]] = None
) -> str:
    """Formats an exhaustive, elegant Markdown session report."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    overall_score = report.scores.overall if report.scores.overall is not None else 0.0

    md = f"""# Interview Assessment Report: {session_id}

**Target Role:** {role}  
**Seniority Level:** {level}  
**Language:** {language}  
**Generated At:** {now_str}  
**Coverage:** {report.coverage_summary}  
**Status:** {report.status.upper()}  

---

## 1. Executive Summary & Scores

| Evaluation Dimension | Score (1-5) | Weight | Normalized Impact |
|:---------------------|:-----------:|:------:|:-----------------:|
| **Relevance** | {report.scores.relevance or 'N/A'}/5.0 | 30% | Direct task alignment |
| **Depth & Evidence** | {report.scores.depth_and_evidence or 'N/A'}/5.0 | 30% | Concrete metrics & tools |
| **Structure & Clarity** | {report.scores.structure_and_clarity or 'N/A'}/5.0 | 20% | Logical STAR flow |
| **Professionalism** | {report.scores.professionalism or 'N/A'}/5.0 | 20% | Ownership & accountability |
| **OVERALL COMPOSITE** | **{overall_score:.1f}/100.0** | **100%** | **{report.status.capitalize()}** |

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

    md += "\n---\n\n## 4. Exemplary Rewritten STAR Answer\n"
    md += f"**Weakest Question Addressed:** {report.weakest_question}\n\n"
    md += f"**Candidate's Spoken Answer:**\n> {report.candidate_original_answer}\n\n"
    md += f"**Recommended High-Impact STAR Response:**\n> {report.rewritten_better_answer}\n"

    if turns_summary:
        md += "\n---\n\n## 5. Live Interview Trajectory & Decision Badges\n\n"
        md += "| Turn | Speaker | Content | Decision Badge | Target Difficulty |\n"
        md += "|:----:|:-------:|:--------|:--------------:|:-----------------:|\n"
        for t in turns_summary:
            turn_no = t.get("turn_no", "-")
            spk = t.get("speaker", "N/A")
            txt = t.get("text", "").replace("|", "/")[:100]
            badge = t.get("badge", "N/A")
            diff = t.get("difficulty", "-")
            md += f"| {turn_no} | {spk} | {txt}... | `{badge}` | D{diff} |\n"

    return md

def save_session_report(
    session_id: str,
    role: str,
    level: str,
    language: str,
    report: EvaluationReport,
    turns_summary: Optional[List[Dict[str, Any]]] = None
) -> str:
    """Saves the session markdown file to reports/session_<id>.md."""
    rep_dir = get_reports_dir()
    filepath = os.path.join(rep_dir, f"session_{session_id}.md")
    content = format_session_markdown(session_id, role, level, language, report, turns_summary)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath

def print_console_report(session_id: str, role: str, level: str, report: EvaluationReport):
    """Prints a structured, readable report to the console."""
    ov = report.scores.overall if report.scores.overall is not None else 0.0
    print("\n" + "=" * 80)
    print(f"INTERVIEW EVALUATION REPORT: {session_id}")
    print(f"Role: {role} | Seniority: {level} | Status: {report.status.upper()}")
    print("=" * 80)
    print(f"OVERALL COMPOSITE SCORE: {ov:.1f} / 100.0")
    print("-" * 80)
    print("DIMENSION SCORES (1.0 to 5.0 scale):")
    print(f"  • Relevance:             {report.scores.relevance or 'N/A'}")
    print(f"  • Depth & Evidence:      {report.scores.depth_and_evidence or 'N/A'}")
    print(f"  • Structure & Clarity:   {report.scores.structure_and_clarity or 'N/A'}")
    print(f"  • Professionalism:       {report.scores.professionalism or 'N/A'}")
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
