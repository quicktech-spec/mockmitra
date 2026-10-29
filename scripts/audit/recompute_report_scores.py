import sys
import os
import json

def recompute_scores_independent(session_data_path):
    print(f"\n================================================================================")
    print(f"INDEPENDENT SCORE RECOMPUTATION FOR: {os.path.basename(session_data_path)}")
    print(f"================================================================================")
    
    if not os.path.exists(session_data_path):
        print(f"File not found: {session_data_path}")
        return False

    with open(session_data_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    rep = data.get("report")
    if not rep:
        # Check if in serverEvents
        events = data.get("serverEvents", [])
        rep = next((e for e in events if e.get("type") == "report_ready"), None)
    
    if not rep:
        print("ERROR: No report_ready payload found in session data.")
        return False

    session_id = data.get("session_id")
    role = data.get("role")
    total_planned = data.get("total_planned", 4)
    turns_summary = rep.get("turns_summary", [])
    
    print(f"Session ID: {session_id}")
    print(f"Role: {role}")
    print(f"Total Planned Questions (N): {total_planned}")
    print(f"Turns Summary Rows Received: {len(turns_summary)}")

    # 1. Independent per-question verification
    independent_q_scores = []
    dim_sums = {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
    scored_count = 0
    answered_count = 0

    print("\n--- Per-Question Scores Table ---")
    print(f"{'Q#':<4} | {'Status':<14} | {'Rel':<5} | {'Dep':<5} | {'Str':<5} | {'Prof':<5} | {'Mean /10':<9} | {'Report /10':<11} | {'Match?'}")
    print("-" * 80)

    for idx, row in enumerate(turns_summary, 1):
        st = row.get("status", "Unknown")
        dims = row.get("dimensions", {})
        rep_score = float(row.get("score_10", row.get("score", 0.0)) or 0.0)

        if str(st).lower() == "scored":
            scored_count += 1
            answered_count += 1
            rel = round(float(dims.get("relevance", 0.0) or 0.0), 1)
            dep = round(float(dims.get("depth_and_evidence", 0.0) or 0.0), 1)
            st_val = round(float(dims.get("structure_and_clarity", 0.0) or 0.0), 1)
            prof = round(float(dims.get("professionalism", 0.0) or 0.0), 1)
            calc_q = round((rel + dep + st_val + prof) / 4.0, 1)
        elif str(st).lower() in ("answer recorded - scoring unavailable", "failed", "unscored"):
            answered_count += 1
            rel, dep, st_val, prof, calc_q = 0.0, 0.0, 0.0, 0.0, 0.0
        else: # Not answered
            rel, dep, st_val, prof, calc_q = 0.0, 0.0, 0.0, 0.0, 0.0

        dim_sums["relevance"] += rel
        dim_sums["depth_and_evidence"] += dep
        dim_sums["structure_and_clarity"] += st_val
        dim_sums["professionalism"] += prof
        independent_q_scores.append(calc_q)

        match_str = "EXACT MATCH" if abs(calc_q - rep_score) < 0.05 else f"DIFF ({calc_q} vs {rep_score})"
        print(f"Q{idx:<3} | {st:<14} | {rel:<5.1f} | {dep:<5.1f} | {st_val:<5.1f} | {prof:<5.1f} | {calc_q:<9.1f} | {rep_score:<11.1f} | {match_str}")

    # 2. Independent Top Dimension Cards (mean over all N planned questions)
    n = max(1, total_planned)
    calc_top_dims = {k: round(dim_sums[k] / n, 1) for k in dim_sums}
    rep_top_dims = rep.get("scores_10", {})

    print("\n--- Top Dimension Averages (Mean across all N questions) ---")
    for k in dim_sums:
        c_v = calc_top_dims[k]
        r_v = round(float(rep_top_dims.get(k, 0.0) or 0.0), 1)
        print(f"  {k:<22}: Computed = {c_v:.1f} / 10 | Report = {r_v:.1f} / 10 | {'MATCH' if abs(c_v - r_v) < 0.05 else 'MISMATCH'}")

    # 3. Independent Headline Score
    sum_q = sum(independent_q_scores)
    calc_headline = round((sum_q / (n * 10.0)) * 100.0, 1)
    rep_scores_dict = rep.get("scores", {})
    rep_headline = round(float(rep_scores_dict.get("overall", 0.0) or 0.0), 1)

    print("\n--- Headline Score Calculation ---")
    print(f"  Formula: Sum(Q1..Q{n}) / ({n} * 10) * 100 = {sum_q:.1f} / {n * 10} * 100")
    print(f"  Computed Headline Score: {calc_headline:.1f} / 100")
    print(f"  Report Headline Score:   {rep_headline:.1f} / 100")
    print(f"  Status: {'EXACT MATCH (0.00 pts diff)' if abs(calc_headline - rep_headline) < 0.05 else f'MISMATCH ({calc_headline} vs {rep_headline})'}")

    # 4. Turn Counts Check
    rep_scored = rep.get("scored_turns_count", 0)
    rep_answered = rep.get("answered_count", 0)
    print("\n--- Question Counts Check ---")
    print(f"  Scored Questions:   Computed = {scored_count} | Report = {rep_scored} | {'MATCH' if scored_count == rep_scored else 'MISMATCH'}")
    print(f"  Answered Questions: Computed = {answered_count} | Report = {rep_answered} | {'MATCH' if answered_count == rep_answered else 'MISMATCH'}")
    print(f"  Total Planned:      Computed = {total_planned} | Report = {rep.get('total_planned_questions')} | {'MATCH' if total_planned == rep.get('total_planned_questions') else 'MISMATCH'}")

    return True

if __name__ == "__main__":
    base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "audit_runs")
    for sess in ["session_a_data.json", "session_b_data.json", "session_c_data.json"]:
        p = os.path.join(base, sess)
        if os.path.exists(p):
            recompute_scores_independent(p)
