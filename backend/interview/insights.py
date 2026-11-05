"""
backend/interview/insights.py

Deterministic Progress Insights (Prompt O2 Task 2):
Compares a candidate's attempts for the same role and device:
- Headline delta vs previous attempt
- Headline delta vs personal best attempt
- Best-improved dimension (with tie handling)
- Weakest dimension in latest attempt (with tie handling)
- Number of attempts
- Strict wording guarantees:
  - 1 attempt: zero comparison lines (no "vs previous", no "vs best")
  - Provisional flag: explicitly includes "(provisional)" on affected scores/comparisons
  - Ties: lists all tied dimensions clearly
"""

from typing import List, Dict, Any, Optional

DIMENSION_KEYS = [
    ("relevance", "Relevance"),
    ("depth_and_evidence", "Depth & Evidence"),
    ("structure_and_clarity", "Structure & Clarity"),
    ("professionalism", "Professionalism")
]

def compute_progress_insights(attempts: List[Any], role: Optional[str] = None) -> Dict[str, Any]:
    """
    Computes deterministic progress insights for a chronological sequence of attempts.
    Attempts can be PracticeHistory OR dictionaries with equivalent fields:
    (role, headline, provisional, relevance, depth_and_evidence, structure_and_clarity, professionalism, date).
    """
    if not attempts:
        return {
            "role": role or "Unknown",
            "total_attempts": 0,
            "has_attempts": False,
            "headline_delta_prev": None,
            "headline_delta_best": None,
            "best_improved_dimensions": [],
            "weakest_dimensions": [],
            "summary_lines": ["No practice attempts recorded yet."]
        }

    # Normalize attempt records into dicts
    norm_attempts = []
    for a in attempts:
        if hasattr(a, "to_dict"):
            d = a.to_dict()
        elif isinstance(a, dict):
            d = a
        else:
            d = {
                "role": getattr(a, "role", ""),
                "headline": float(getattr(a, "headline", 0.0) or 0.0),
                "provisional": bool(getattr(a, "provisional", False)),
                "relevance": float(getattr(a, "relevance", 0.0) or 0.0),
                "depth_and_evidence": float(getattr(a, "depth_and_evidence", 0.0) or 0.0),
                "structure_and_clarity": float(getattr(a, "structure_and_clarity", 0.0) or 0.0),
                "professionalism": float(getattr(a, "professionalism", 0.0) or 0.0),
                "date": str(getattr(a, "date_utc", getattr(a, "date", "")))
            }
        norm_attempts.append(d)

    target_role = role or norm_attempts[-1].get("role", "Unknown")
    role_attempts = [a for a in norm_attempts if not target_role or a.get("role", "").lower() == target_role.lower()]
    if not role_attempts:
        role_attempts = norm_attempts

    total_attempts = len(role_attempts)
    latest = role_attempts[-1]
    is_prov = bool(latest.get("provisional", False))
    latest_hl = float(latest.get("headline", 0.0))

    # Helper to extract 4 dimensions
    def get_dims(att):
        if "dimension_scores" in att and isinstance(att["dimension_scores"], dict):
            ds = att["dimension_scores"]
            return {
                "Relevance": float(ds.get("relevance", 0.0)),
                "Depth & Evidence": float(ds.get("depth_and_evidence", 0.0)),
                "Structure & Clarity": float(ds.get("structure_and_clarity", 0.0)),
                "Professionalism": float(ds.get("professionalism", 0.0)),
            }
        return {
            "Relevance": float(att.get("relevance", 0.0)),
            "Depth & Evidence": float(att.get("depth_and_evidence", 0.0)),
            "Structure & Clarity": float(att.get("structure_and_clarity", 0.0)),
            "Professionalism": float(att.get("professionalism", 0.0)),
        }

    latest_dims = get_dims(latest)

    # 1. Weakest dimension in latest attempt
    min_dim_score = min(latest_dims.values()) if latest_dims else 0.0
    weakest_dims = [k for k, v in latest_dims.items() if round(v, 2) == round(min_dim_score, 2)]

    prov_suffix = " (provisional)" if is_prov else ""
    if len(weakest_dims) > 1:
        weakest_text = f"Weakest dimensions: {', '.join(weakest_dims)} (tied at {min_dim_score:.1f}/10){prov_suffix}"
    else:
        weakest_text = f"Weakest dimension: {weakest_dims[0]} ({min_dim_score:.1f}/10){prov_suffix}"

    # CASE A: Exactly 1 attempt
    if total_attempts == 1:
        summary_lines = [
            f"Practice attempts: 1",
            f"Headline score: {latest_hl:.1f}/100{prov_suffix}",
            weakest_text
        ]
        return {
            "role": target_role,
            "total_attempts": 1,
            "has_attempts": True,
            "latest_headline": latest_hl,
            "is_provisional": is_prov,
            "headline_delta_prev": None,
            "headline_delta_best": None,
            "best_attempt_headline": latest_hl,
            "best_improved_dimensions": [],
            "best_improvement_delta": None,
            "weakest_dimensions": weakest_dims,
            "weakest_score": min_dim_score,
            "summary_lines": summary_lines
        }

    # CASE B: Multiple attempts (>= 2)
    prev = role_attempts[-2]
    prev_hl = float(prev.get("headline", 0.0))
    prev_prov = bool(prev.get("provisional", False))
    delta_prev = round(latest_hl - prev_hl, 1)

    best_attempt = max(role_attempts, key=lambda a: float(a.get("headline", 0.0)))
    best_hl = float(best_attempt.get("headline", 0.0))
    best_prov = bool(best_attempt.get("provisional", False))
    delta_best = round(latest_hl - best_hl, 1)

    # Headline comparison lines
    delta_prev_prov = " (provisional)" if (is_prov or prev_prov) else ""
    if delta_prev > 0:
        prev_line = f"Headline delta vs previous: +{delta_prev:.1f} points vs previous attempt{delta_prev_prov}"
    elif delta_prev < 0:
        prev_line = f"Headline delta vs previous: {delta_prev:.1f} points vs previous attempt{delta_prev_prov}"
    else:
        prev_line = f"Headline delta vs previous: 0.0 points vs previous attempt (unchanged){delta_prev_prov}"

    delta_best_prov = " (provisional)" if (is_prov or best_prov) else ""
    if latest_hl >= best_hl and delta_best == 0.0:
        best_line = f"Matches personal best ({best_hl:.1f}/100){delta_best_prov}"
    else:
        sign = "+" if delta_best > 0 else ""
        best_line = f"Headline delta vs best: {sign}{delta_best:.1f} points (best: {best_hl:.1f}/100){delta_best_prov}"

    # Best-improved dimension
    prev_dims = get_dims(prev)
    dim_deltas = {
        k: round(latest_dims[k] - prev_dims.get(k, 0.0), 1)
        for k in latest_dims
    }
    max_delta = max(dim_deltas.values()) if dim_deltas else 0.0
    improved_prov = " (provisional)" if (is_prov or prev_prov) else ""

    if max_delta > 0:
        best_improved_dims = [k for k, d in dim_deltas.items() if round(d, 2) == round(max_delta, 2)]
        if len(best_improved_dims) > 1:
            improved_line = f"Best-improved dimensions: {', '.join(best_improved_dims)} (each +{max_delta:.1f} points){improved_prov}"
        else:
            improved_line = f"Best-improved dimension: {best_improved_dims[0]} (+{max_delta:.1f} points){improved_prov}"
    elif max_delta == 0:
        best_improved_dims = [k for k, d in dim_deltas.items() if round(d, 2) == 0.0]
        improved_line = f"Dimension scores unchanged vs previous attempt{improved_prov}"
    else:
        best_improved_dims = [k for k, d in dim_deltas.items() if round(d, 2) == round(max_delta, 2)]
        improved_line = f"Smallest decline: {', '.join(best_improved_dims)} ({max_delta:.1f} points){improved_prov}"

    summary_lines = [
        f"Practice attempts: {total_attempts}",
        f"Headline score: {latest_hl:.1f}/100{prov_suffix}",
        prev_line,
        best_line,
        improved_line,
        weakest_text
    ]

    return {
        "role": target_role,
        "total_attempts": total_attempts,
        "has_attempts": True,
        "latest_headline": latest_hl,
        "is_provisional": is_prov,
        "headline_delta_prev": delta_prev,
        "headline_delta_best": delta_best,
        "best_attempt_headline": best_hl,
        "best_improved_dimensions": best_improved_dims,
        "best_improvement_delta": max_delta,
        "weakest_dimensions": weakest_dims,
        "weakest_score": min_dim_score,
        "summary_lines": summary_lines
    }
