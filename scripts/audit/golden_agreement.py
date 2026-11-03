#!/usr/bin/env python3
"""
scripts/audit/golden_agreement.py

Computes agreement metrics between human evaluation scores and model evaluation scores:
- Dimensions: relevance, depth, structure, professionalism, and overall.
- Metrics per dimension:
  * Pearson correlation (r)
  * Spearman rank correlation (rho)
  * Mean Absolute Error (MAE)
  * Mean Bias (model - human)
- Tier-ordering accuracy:
  * Verifies whether mean scores follow: strong > mediocre > weak >= off-topic.
  * Pairwise tier concordant percentage.
- Works with partially filled human scores (requires >= 10 filled rows).
- Prints a clear summary table and exits non-zero if r < 0.70 overall.
"""

import os
import sys
import csv
import math
import argparse
from typing import Dict, List, Tuple, Optional, Any

# Dimension key mappings
DIMENSIONS = ["relevance", "depth", "structure", "professionalism", "overall"]

HUMAN_COL_MAP = {
    "relevance": ["relevance_1_5", "relevance"],
    "depth": ["depth_1_5", "depth", "depth_and_evidence"],
    "structure": ["structure_1_5", "structure", "structure_and_clarity"],
    "professionalism": ["professionalism_1_5", "professionalism"],
    "overall": ["overall", "overall_1_5", "overall_score"]
}

MODEL_COL_MAP = {
    "relevance": ["relevance", "relevance_1_5"],
    "depth": ["depth_and_evidence", "depth_1_5", "depth"],
    "structure": ["structure_and_clarity", "structure_1_5", "structure"],
    "professionalism": ["professionalism", "professionalism_1_5"],
    "overall": ["overall", "overall_1_5", "overall_score"]
}

TIER_ORDER = {
    "strong": 4,
    "mediocre": 3,
    "weak": 2,
    "off-topic": 1
}


def _find_col(row: Dict[str, str], candidates: List[str]) -> Optional[str]:
    row_keys_lower = {k.strip().lower(): k for k in row.keys()}
    for c in candidates:
        if c.lower() in row_keys_lower:
            return row_keys_lower[c.lower()]
    return None


def _rank_data(values: List[float]) -> List[float]:
    """Computes fractional ranks for a list of floats (handling ties)."""
    n = len(values)
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and math.isclose(indexed[j + 1][1], indexed[i][1], abs_tol=1e-7):
            j += 1
        avg_rank = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def pearson_r(x: List[float], y: List[float]) -> float:
    """Computes Pearson correlation coefficient between two lists of floats."""
    n = len(x)
    if n < 2:
        return 0.0
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    var_x = sum((xi - mean_x) ** 2 for xi in x)
    var_y = sum((yi - mean_y) ** 2 for yi in y)
    if var_x < 1e-12 or var_y < 1e-12:
        return 0.0
    cov = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    r = cov / (math.sqrt(var_x) * math.sqrt(var_y))
    return max(-1.0, min(1.0, r))


def spearman_rho(x: List[float], y: List[float]) -> float:
    """Computes Spearman rank correlation coefficient between two lists of floats."""
    if len(x) < 2:
        return 0.0
    ranks_x = _rank_data(x)
    ranks_y = _rank_data(y)
    return pearson_r(ranks_x, ranks_y)


def compute_agreement(
    human_rows: List[Dict[str, Any]],
    model_rows: List[Dict[str, Any]],
    key_rows: Optional[List[Dict[str, Any]]] = None,
    min_rows: int = 10,
    threshold: float = 0.70
) -> Dict[str, Any]:
    """
    Computes agreement metrics between paired human and model scores.
    """
    # Index model rows by row_id
    model_by_id: Dict[str, Dict[str, Any]] = {}
    for r in model_rows:
        rid = str(r.get("row_id") or r.get("id") or "").strip()
        if rid:
            model_by_id[rid] = r

    # Index key rows by row_id
    key_by_id: Dict[str, str] = {}
    if key_rows:
        for r in key_rows:
            rid = str(r.get("row_id") or r.get("id") or "").strip()
            tier = str(r.get("tier") or "").strip().lower()
            if rid:
                key_by_id[rid] = tier

    # Check if model overall scores are on a 1-10 scale across the dataset
    max_model_overall = 5.0
    for m in model_rows:
        col = _find_col(m, MODEL_COL_MAP["overall"])
        if col and str(m.get(col, "")).strip():
            try:
                v = float(m[col])
                if v > max_model_overall:
                    max_model_overall = v
            except (ValueError, TypeError):
                pass
    overall_scale_divisor = 2.0 if max_model_overall > 5.0 else 1.0

    # Match and filter filled human rows
    matched_pairs: List[Dict[str, Any]] = []
    for h in human_rows:
        rid = str(h.get("row_id") or h.get("id") or "").strip()
        if not rid or rid not in model_by_id:
            continue
        m = model_by_id[rid]

        # Extract human scores
        h_scores: Dict[str, float] = {}
        valid = True
        for dim in ["relevance", "depth", "structure", "professionalism"]:
            col = _find_col(h, HUMAN_COL_MAP[dim])
            if not col or not str(h.get(col, "")).strip():
                valid = False
                break
            try:
                h_scores[dim] = float(h[col])
            except (ValueError, TypeError):
                valid = False
                break

        if not valid:
            continue  # Row is not filled by human

        # Compute human overall if not directly provided
        col_overall = _find_col(h, HUMAN_COL_MAP["overall"])
        if col_overall and str(h.get(col_overall, "")).strip():
            try:
                h_scores["overall"] = float(h[col_overall])
            except (ValueError, TypeError):
                h_scores["overall"] = sum(h_scores[d] for d in ["relevance", "depth", "structure", "professionalism"]) / 4.0
        else:
            h_scores["overall"] = sum(h_scores[d] for d in ["relevance", "depth", "structure", "professionalism"]) / 4.0

        # Extract model scores
        m_scores: Dict[str, float] = {}
        for dim in ["relevance", "depth", "structure", "professionalism"]:
            col = _find_col(m, MODEL_COL_MAP[dim])
            if col and str(m.get(col, "")).strip():
                try:
                    m_scores[dim] = float(m[col])
                except (ValueError, TypeError):
                    m_scores[dim] = 0.0
            else:
                m_scores[dim] = 0.0

        col_m_overall = _find_col(m, MODEL_COL_MAP["overall"])
        if col_m_overall and str(m.get(col_m_overall, "")).strip():
            try:
                raw_m_overall = float(m[col_m_overall])
                m_scores["overall"] = raw_m_overall / overall_scale_divisor
            except (ValueError, TypeError):
                m_scores["overall"] = sum(m_scores[d] for d in ["relevance", "depth", "structure", "professionalism"]) / 4.0
        else:
            m_scores["overall"] = sum(m_scores[d] for d in ["relevance", "depth", "structure", "professionalism"]) / 4.0

        tier = key_by_id.get(rid, "")
        matched_pairs.append({
            "row_id": rid,
            "human": h_scores,
            "model": m_scores,
            "tier": tier
        })

    n_matched = len(matched_pairs)
    if n_matched < min_rows:
        return {
            "status": "INSUFFICIENT_DATA",
            "count": n_matched,
            "min_required": min_rows,
            "dimensions": {},
            "tier_ordering": {},
            "passed": False,
            "reason": f"Only {n_matched} human-scored rows available (< {min_rows} minimum)."
        }

    # Compute metrics per dimension
    dim_results = {}
    for dim in DIMENSIONS:
        h_vals = [p["human"][dim] for p in matched_pairs]
        m_vals = [p["model"][dim] for p in matched_pairs]

        r = pearson_r(h_vals, m_vals)
        rho = spearman_rho(h_vals, m_vals)
        mae = sum(abs(m - h) for h, m in zip(h_vals, m_vals)) / n_matched
        mean_bias = sum(m - h for h, m in zip(h_vals, m_vals)) / n_matched

        dim_results[dim] = {
            "pearson_r": round(r, 4),
            "spearman_rho": round(rho, 4),
            "mae": round(mae, 4),
            "mean_bias": round(mean_bias, 4)
        }

    # Tier ordering accuracy
    tier_scores: Dict[str, List[float]] = {"strong": [], "mediocre": [], "weak": [], "off-topic": []}
    for p in matched_pairs:
        t = p["tier"]
        if t in tier_scores:
            tier_scores[t].append(p["model"]["overall"])

    tier_means = {}
    for t, scores in tier_scores.items():
        tier_means[t] = sum(scores) / len(scores) if scores else None

    # Check ordering: strong > mediocre > weak >= off-topic
    order_conditions = []
    if tier_means.get("strong") is not None and tier_means.get("mediocre") is not None:
        order_conditions.append(tier_means["strong"] > tier_means["mediocre"])
    if tier_means.get("mediocre") is not None and tier_means.get("weak") is not None:
        order_conditions.append(tier_means["mediocre"] > tier_means["weak"])
    if tier_means.get("weak") is not None and tier_means.get("off-topic") is not None:
        order_conditions.append(tier_means["weak"] >= tier_means["off-topic"])

    tier_order_holds = all(order_conditions) if order_conditions else False

    # Pairwise concordance
    concordant = 0
    total_pairs = 0
    for i in range(len(matched_pairs)):
        for j in range(i + 1, len(matched_pairs)):
            t_i = TIER_ORDER.get(matched_pairs[i]["tier"], 0)
            t_j = TIER_ORDER.get(matched_pairs[j]["tier"], 0)
            if t_i != t_j:
                s_i = matched_pairs[i]["model"]["overall"]
                s_j = matched_pairs[j]["model"]["overall"]
                total_pairs += 1
                if (t_i > t_j and s_i >= s_j) or (t_i < t_j and s_i <= s_j):
                    concordant += 1

    pairwise_acc = (concordant / total_pairs) if total_pairs > 0 else 0.0

    overall_r = dim_results["overall"]["pearson_r"]
    passed = (overall_r >= threshold) and tier_order_holds

    return {
        "status": "PASS" if passed else "FAIL",
        "count": n_matched,
        "min_required": min_rows,
        "overall_r": overall_r,
        "threshold": threshold,
        "dimensions": dim_results,
        "tier_ordering": {
            "tier_means": tier_means,
            "order_holds": tier_order_holds,
            "pairwise_concordance_pct": round(pairwise_acc * 100.0, 2)
        },
        "passed": passed,
        "reason": f"Overall Pearson r = {overall_r:.4f} (threshold >= {threshold}) | Tier order holds: {tier_order_holds}"
    }


def print_report(res: Dict[str, Any]):
    print("=" * 80)
    print("AI INTERVIEWER - GOLDEN SET v2 AGREEMENT REPORT")
    print("=" * 80)
    print(f"Status:             {res.get('status')}")
    print(f"Evaluated Pairs:    {res.get('count')} (Minimum required: {res.get('min_required')})")
    print(f"Summary:            {res.get('reason')}")
    print("-" * 80)

    if res.get("status") == "INSUFFICIENT_DATA":
        print(f"[WARN] {res.get('reason')}")
        return

    print(f"{'Dimension':<18} | {'Pearson r':<11} | {'Spearman rho':<14} | {'MAE':<9} | {'Mean Bias'}")
    print("-" * 80)
    for dim in DIMENSIONS:
        m = res["dimensions"].get(dim, {})
        print(f"{dim:<18} | {m.get('pearson_r', 0.0):<11.4f} | {m.get('spearman_rho', 0.0):<14.4f} | {m.get('mae', 0.0):<9.4f} | {m.get('mean_bias', 0.0):+.4f}")
    print("-" * 80)

    t = res.get("tier_ordering", {})
    tm = t.get("tier_means", {})
    print("Tier Averages (Model Overall 1-5 scale):")
    for tier in ["strong", "mediocre", "weak", "off-topic"]:
        score_val = tm.get(tier)
        score_str = f"{score_val:.2f}/5.0" if score_val is not None else "N/A"
        print(f"  - {tier.capitalize():<12}: {score_str}")
    print(f"Average Order Holds (Strong > Mediocre > Weak >= Off-Topic): {t.get('order_holds')}")
    print(f"Pairwise Concordance: {t.get('pairwise_concordance_pct', 0.0):.1f}%")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description="Evaluate agreement between human scores and model scores.")
    parser.add_argument("--human", default="data/golden_set/for_human_scoring_v2.csv", help="Path to human scoring CSV")
    parser.add_argument("--model", required=True, help="Path to model scores CSV")
    parser.add_argument("--key", default="data/golden_set/answer_key_DO_NOT_OPEN.csv", help="Path to answer key CSV")
    parser.add_argument("--min-rows", type=int, default=10, help="Minimum human-scored rows required (default: 10)")
    parser.add_argument("--threshold", type=float, default=0.70, help="Pearson r threshold for pass (default: 0.70)")
    parser.add_argument("--quiet", action="store_true", help="Quiet output")

    args = parser.parse_args()

    if not os.path.exists(args.human):
        print(f"Error: Human CSV file not found at {args.human}")
        sys.exit(2)
    if not os.path.exists(args.model):
        print(f"Error: Model CSV file not found at {args.model}")
        sys.exit(2)

    with open(args.human, "r", encoding="utf-8") as f:
        human_rows = list(csv.DictReader(f))

    with open(args.model, "r", encoding="utf-8") as f:
        model_rows = list(csv.DictReader(f))

    key_rows = []
    if os.path.exists(args.key):
        with open(args.key, "r", encoding="utf-8") as f:
            key_rows = list(csv.DictReader(f))

    res = compute_agreement(
        human_rows=human_rows,
        model_rows=model_rows,
        key_rows=key_rows,
        min_rows=args.min_rows,
        threshold=args.threshold
    )

    if not args.quiet:
        print_report(res)

    if res.get("status") == "INSUFFICIENT_DATA":
        sys.exit(2)
    elif not res.get("passed"):
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
