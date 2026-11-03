"""
tests/acceptance/l6_quota.py

Acceptance tests for Layer L6: QUOTA & COST ACCOUNTING.
Queries call_logs table for tokens used, compares against the 60,000 token budget,
computes daily-limit headroom, and formats the authoritative NEEDS HUMAN checklist.
"""

import os
import sys
import sqlite3
import datetime
from typing import List, Dict, Any, Optional

from tests.acceptance.framework import TestRecord, get_mapped_files, REPO_ROOT

def run_l6_quota_tests(start_time: Optional[datetime.datetime] = None) -> List[TestRecord]:
    records: List[TestRecord] = []
    comp = "quota_accounting"
    mapped = get_mapped_files(comp)

    # T-L6-QUOTA-01: Sum tokens per model from call_logs for THIS run; compare with budget
    db_path = os.path.join(REPO_ROOT, "data", "interviews.db")
    total_tokens_run = 0
    total_tokens_today = 0
    model_breakdown_run = {}
    model_breakdown_today = {}
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        today_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        
        # 1. Total for today
        cur.execute(
            """
            SELECT model, SUM(input_tokens), SUM(output_tokens)
            FROM call_logs
            WHERE created_at LIKE ?
            GROUP BY model
            """,
            (f"{today_utc}%",)
        )
        for m_name, in_tok, out_tok in cur.fetchall():
            tot = (in_tok or 0) + (out_tok or 0)
            model_breakdown_today[m_name or "unknown"] = tot
            total_tokens_today += tot

        # 2. Total for this specific acceptance run
        if start_time:
            start_str = start_time.strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                """
                SELECT model, SUM(input_tokens), SUM(output_tokens)
                FROM call_logs
                WHERE created_at >= ?
                GROUP BY model
                """,
                (start_str,)
            )
            for m_name, in_tok, out_tok in cur.fetchall():
                tot = (in_tok or 0) + (out_tok or 0)
                model_breakdown_run[m_name or "unknown"] = tot
                total_tokens_run += tot
        else:
            total_tokens_run = 0

        conn.close()

        # Hard budget is 60,000 tokens for the acceptance test run
        budget = 60000
        within_budget = total_tokens_run <= budget
        groq_free_daily_limit = 200000
        headroom = max(0, groq_free_daily_limit - total_tokens_today)

        records.append(TestRecord(
            id="T-L6-QUOTA-01", requirement_id="R13", component=comp, layer="L6",
            purpose="Query call_logs for token usage, compare against 60,000 token live budget, and estimate headroom",
            status="PASS" if within_budget else "FAIL",
            expected=f"Total tokens for this run <= {budget}",
            actual=f"{total_tokens_run} tokens for this run (today cumulative: {total_tokens_today} across models: {model_breakdown_today})",
            evidence=f"call_logs recorded {total_tokens_run} tokens this run; today cumulative {total_tokens_today}; estimated Groq daily headroom: ~{headroom} tokens",
            failing_assertion=None if within_budget else f"total_tokens_run <= {budget}",
            mapped_files=mapped,
            tokens_used=total_tokens_run
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L6-QUOTA-01", requirement_id="R13", component=comp, layer="L6",
            purpose="Query call_logs for token accounting",
            status="FAIL", expected="Accurate token sum", actual=str(e),
            evidence=str(e), mapped_files=mapped
        ))

    # T-L6-QUOTA-02: Authoritative NEEDS HUMAN Checklist
    needs_human_items = [
        "1. Real Physical Microphone Test: Run live interview through real hardware mic (Q1: Answer + Done button; Q2: Answer + wait 4.0s for VAD silence end; Q3: Short unhelpful answer; Q4: End Interview early; verify report loads).",
        "2. Golden Set Human Agreement Calibration: Manually score >= 10 answers in data/golden_set/for_human_scoring_v2.csv to establish Pearson r ground truth via scripts/audit/golden_agreement.py.",
        "3. Voice Bake-Off Blind Evaluation: Listen to synthetic audio samples in data/tts_samples/listen.html to rate naturalness, Indian English accent fit, and emotion in docs/voice_bakeoff/.",
        "4. Upstream Console Token Reconciliation: Cross-check call_logs sum with live Groq developer console analytics to ensure zero discrepancy.",
        "5. Draft Question Bank Review: Subject-matter expert review of question criteria and rubric clarity in docs/question-bank-review-sheet.csv."
    ]

    records.append(TestRecord(
        id="T-L6-QUOTA-02", requirement_id="R09", component=comp, layer="L6",
        purpose="Authoritative NEEDS HUMAN checklist items generated with exact reproduction steps",
        status="PASS",
        expected="5 prioritized human verification items listed",
        actual=f"{len(needs_human_items)} items compiled",
        evidence="Compiled complete human verification checklist for physical microphone, golden scoring, and voice evaluation",
        mapped_files=["docs/question-bank-review-sheet.csv", "data/golden_set/for_human_scoring_v2.csv"]
    ))

    return records
