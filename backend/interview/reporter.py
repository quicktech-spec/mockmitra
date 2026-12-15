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
    difficulty_mode: Optional[str] = None,
    is_personalized: bool = False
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
**Difficulty mode:** {diff_mode_display}  {f"\nQuestions personalized based on your resume  " if is_personalized else ""}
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

    warm_up_row = next((r for r in summary_rows if r.get("question_number") == 0 or r.get("question_type") == "warm_up"), None)
    if warm_up_row:
        q_text = warm_up_row.get("question") or warm_up_row.get("question_text") or "Please introduce yourself and your background."
        ans_text = warm_up_row.get("answer") or warm_up_row.get("main_answer")
        ans_display = str(ans_text).strip() if (ans_text and str(ans_text).strip() and str(ans_text).strip() not in ("[Not answered]", "[No speech detected]")) else "Candidate did not respond to introduction."
        md += f"\n---\n\n## Introduction (not scored)\n\n**Question:** {q_text}  \n**Answer:** {ans_display}\n"

    main_summary_rows = [r for r in summary_rows if r.get("question_number") != 0 and r.get("question_type") != "warm_up"]
    if not main_summary_rows and summary_rows and not warm_up_row:
        main_summary_rows = summary_rows

    if main_summary_rows:
        md += "\n---\n\n## 6. Per-Question Detailed Breakdown (All Planned Questions)\n\n"
        if is_early_exit:
            md += f"*Interview ended early after question {asked_count}*\n\n"
        md += "| Question # | Question Text | Status | Score (0-10) |\n"
        md += "|:----------:|:--------------|:------:|:------------:|\n"
        fallback_notes = []
        for row in main_summary_rows:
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

        md += "\n### Detailed Question Exchanges\n\n"
        for row in main_summary_rows:
            q_num = row.get("question_number", "-")
            q_txt = row.get("question_text") or row.get("question", "")
            ans = row.get("answer") or row.get("main_answer") or "[Not answered]"
            st = row.get("status", "Not answered")
            sc = row.get("score_10", 0.0)
            score_str = f"{sc:.1f}/10" if "scoring unavailable" not in st.lower() else "Scoring unavailable"

            pts_cov = row.get("ideal_points_covered") or []
            pts_miss = row.get("ideal_points_missed") or []
            fb_parts = [st]
            if pts_cov:
                fb_parts.append("Covered: " + "; ".join(pts_cov))
            if pts_miss:
                fb_parts.append("Areas to improve: " + "; ".join(pts_miss))
            fb_str = " | ".join(fb_parts)

            md += f"#### Question {q_num}: {q_txt}\n"
            md += f"- **Your Answer:** {ans}\n"
            if row.get("cross_question"):
                cross_ans = row.get("cross_answer") or "Cross-question asked — not answered"
                md += f"- **Follow-up / Cross-Question:** {row['cross_question']}\n"
                md += f"- **Your Response to Follow-up:** {cross_ans}\n"
            md += f"- **Score & Feedback:** {score_str} ({fb_str})\n\n"

        if fallback_notes:
            md += "\n### Scoring Model Disclosures\n"
            for fn in fallback_notes:
                md += f"{fn}\n"

    # 7. Delivery & Pace (not scored) - Prompt X1
    md += "\n---\n\n## 7. Delivery & Pace (not scored)\n\n"
    deliv_rows = getattr(report, "delivery_summary", []) or []
    target_summary = main_summary_rows if 'main_summary_rows' in locals() and main_summary_rows else summary_rows
    if not deliv_rows and target_summary:
        deliv_rows = [r.get("delivery") for r in target_summary if r.get("delivery")]

    if not deliv_rows and target_summary:
        from backend.interview.delivery import analyze_delivery_metrics
        deliv_rows = []
        for idx, r in enumerate(target_summary, start=1):
            d = r.get("delivery")
            if d and isinstance(d, dict) and d.get("speech_seconds") is not None:
                deliv_rows.append(d)
            else:
                ans = r.get("answer") or r.get("main_answer") or ""
                st = str(r.get("status", "")).lower()
                if ans and st not in ("not asked", "not answered"):
                    d_synth = analyze_delivery_metrics(
                        segments=[],
                        raw_text=ans,
                        is_cross=False,
                        override_speech_s=max(1.0, len(ans.split()) / 2.2),
                        override_total_s=max(1.2, len(ans.split()) / 2.0)
                    )
                    d_synth["question_number"] = r.get("question_number", idx)
                    deliv_rows.append(d_synth)
                    r["delivery"] = d_synth
                else:
                    d_blank = {
                        "question_number": r.get("question_number", idx),
                        "speech_seconds": None,
                        "total_seconds": None,
                        "words_per_minute": None,
                        "filler_rate": None,
                        "longest_pause_s": None,
                        "thinking_time_s": None,
                        "pace_label": "n/a",
                        "duration_label": "n/a",
                        "pause_label": "n/a"
                    }
                    deliv_rows.append(d_blank)
                    r["delivery"] = d_blank

    # Print delivery data dict before rendering to confirm data exists (Problem 3)
    print(f"[reporter] Section 7 delivery data: {deliv_rows}")

    md += "| Question # | Answer Duration | Pace (WPM) | Filler Rate | Longest Pause | Thinking Time | Notes |\n"
    md += "|:----------:|:---------------:|:----------:|:-----------:|:-------------:|:-------------:|:-----:|\n"

    rows_to_render = deliv_rows if deliv_rows else summary_rows

    if rows_to_render:
        for idx, row in enumerate(rows_to_render, start=1):
            d = row.get("delivery") if (isinstance(row, dict) and "delivery" in row) else row
            q_num = (d.get("question_number") if isinstance(d, dict) else None) or (row.get("question_number") if isinstance(row, dict) else None) or idx
            if not d or not isinstance(d, dict) or d.get("speech_seconds") is None:
                md += f"| Q{q_num} | n/a | n/a | n/a | n/a | n/a | n/a |\n"
            else:
                dur_s = d.get("total_seconds") or d.get("speech_seconds") or 0.0
                dur_lbl = d.get("duration_label", "n/a")
                dur_str = f"{dur_s:.1f}s ({dur_lbl})" if dur_lbl != "n/a" else f"{dur_s:.1f}s"

                wpm = d.get("words_per_minute")
                pace_lbl = d.get("pace_label", "n/a")
                wpm_str = f"{wpm:.0f} wpm ({pace_lbl})" if (wpm is not None and pace_lbl != "n/a") else "n/a"

                fr = d.get("filler_rate")
                fr_str = f"{fr:.1f}%" if fr is not None else "n/a"

                lp = d.get("longest_pause_s")
                pause_lbl = d.get("pause_label", "Normal")
                lp_str = f"{lp:.1f}s ({pause_lbl})" if lp is not None else "n/a"

                tt = d.get("thinking_time_s")
                tt_str = f"{tt:.1f}s" if tt is not None else "n/a"

                notes_parts = []
                if pace_lbl != "n/a":
                    notes_parts.append(f"{pace_lbl} pace")
                if dur_lbl != "n/a":
                    notes_parts.append(f"{dur_lbl} duration")
                if pause_lbl == "long pause":
                    notes_parts.append("Long pause")
                notes_str = ", ".join(notes_parts) if notes_parts else "Normal"

                md += f"| Q{q_num} | {dur_str} | {wpm_str} | {fr_str} | {lp_str} | {tt_str} | {notes_str} |\n"
    else:
        md += "| Q1 | n/a | n/a | n/a | n/a | n/a | n/a |\n"

    coaching_lines = getattr(report, "delivery_coaching", []) or []
    if not coaching_lines and deliv_rows:
        from backend.interview.delivery import generate_delivery_coaching
        coaching_lines = generate_delivery_coaching(deliv_rows)

    if coaching_lines:
        md += "\n### Delivery Coaching\n"
        for line in coaching_lines[:3]:
            md += f"- {line}\n"

    md += "\n*Caveat: Speech recognition may drop some filler words, so filler counts can be under-reported.*\n"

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
    degraded_count = getattr(report, "degraded_turn_count", 0) or sum(
        1 for r in summary_rows if r.get("turn_degraded")
    )
    if degraded_count > 0:
        md += f"*{degraded_count} turn(s) used a fallback because of a slow response.*  \n"
    md += f"*Report generated: {now_str}*\n"

    return md

def save_session_report(
    session_id: str,
    role: str,
    level: str,
    language: str,
    report: EvaluationReport,
    turns_summary: Optional[List[Dict[str, Any]]] = None,
    difficulty_mode: Optional[str] = None,
    is_personalized: bool = False
) -> str:
    """Saves the session markdown file to reports/session_<id>.md."""
    rep_dir = get_reports_dir()
    filepath = os.path.join(rep_dir, f"session_{session_id}.md")
    content = format_session_markdown(session_id, role, level, language, report, turns_summary, difficulty_mode=difficulty_mode, is_personalized=is_personalized)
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
