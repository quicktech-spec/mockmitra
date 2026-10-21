#!/usr/bin/env python3
"""
Usage and Cost Reporting Script
Aggregates telemetry across LLM, STT, and TTS calls from the call_logs table.
Guarantees secrets and candidate answer texts are never revealed.
"""

import os
import sys
import argparse
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.db.call_logger import get_usage_summary, get_today_cost

def format_report(org_id: str = None, days: int = 30) -> str:
    summary = get_usage_summary(organization_id=org_id, days=days)
    today_cost = get_today_cost(organization_id=org_id)

    lines = []
    lines.append("=" * 80)
    lines.append(f"AI INTERVIEWER - TELEMETRY & ESTIMATED COST REPORT")
    lines.append(f"Scope: Organization: {org_id or 'ALL'} | Lookback: Last {days} days")
    lines.append(f"Today's Estimated Cost: ${today_cost:.5f} USD")
    lines.append("=" * 80)
    lines.append(f"{'Provider':<12} | {'Model':<24} | {'Type':<6} | {'Calls':<6} | {'Tokens/Units':<12} | {'Avg Latency':<12} | {'Est. Cost ($)'}")
    lines.append("-" * 80)

    total_calls = 0
    total_tokens = 0
    total_cost = 0.0

    for row in summary:
        prov = row["provider"][:12]
        model = row["model"][:24]
        ctype = row["call_type"][:6]
        calls = row["total_calls"]
        tokens = row["total_tokens"]
        latency = f"{row['avg_latency_ms']:.1f} ms"
        cost = f"${row['total_cost_usd']:.5f}"

        total_calls += calls
        total_tokens += tokens
        total_cost += row["total_cost_usd"]

        lines.append(f"{prov:<12} | {model:<24} | {ctype:<6} | {calls:<6} | {tokens:<12} | {latency:<12} | {cost}")

    lines.append("-" * 80)
    lines.append(f"{'TOTAL':<12} | {'All Models':<24} | {'ALL':<6} | {total_calls:<6} | {total_tokens:<12} | {'--':<12} | ${total_cost:.5f}")
    lines.append("=" * 80)
    return "\n".join(lines)

def main():
    parser = argparse.ArgumentParser(description="Generate LLM, STT, and TTS usage and cost report.")
    parser.add_argument("--org", type=str, default=None, help="Filter by organization ID")
    parser.add_argument("--days", type=int, default=30, help="Number of days to look back (default: 30)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON data")
    args = parser.parse_args()

    if args.json:
        data = {
            "organization_id": args.org,
            "days": args.days,
            "today_cost_usd": get_today_cost(organization_id=args.org),
            "breakdown": get_usage_summary(organization_id=args.org, days=args.days)
        }
        print(json.dumps(data, indent=2))
    else:
        print(format_report(org_id=args.org, days=args.days))

if __name__ == "__main__":
    main()
