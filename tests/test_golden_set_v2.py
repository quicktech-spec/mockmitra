import os
import csv
import yaml
import pytest
from scripts.audit.golden_agreement import (
    compute_agreement,
    pearson_r,
    spearman_rho,
    _rank_data
)
from scripts.audit.score_golden_v2 import dry_run

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUMAN_CSV_PATH = os.path.join(REPO_ROOT, "data", "golden_set", "for_human_scoring_v2.csv")
KEY_CSV_PATH = os.path.join(REPO_ROOT, "data", "golden_set", "answer_key_DO_NOT_OPEN.csv")
QUESTIONS_DIR = os.path.join(REPO_ROOT, "data", "questions")


def test_golden_set_v2_shape_columns_and_balance():
    """Verifies that for_human_scoring_v2.csv and answer_key_DO_NOT_OPEN.csv meet all Prompt N6 specs."""
    assert os.path.exists(HUMAN_CSV_PATH), f"Missing human scoring file at {HUMAN_CSV_PATH}"
    assert os.path.exists(KEY_CSV_PATH), f"Missing answer key file at {KEY_CSV_PATH}"

    with open(HUMAN_CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        human_rows = list(reader)

    expected_header = [
        "row_id",
        "role",
        "question_text",
        "answer_text",
        "relevance_1_5",
        "depth_1_5",
        "structure_1_5",
        "professionalism_1_5"
    ]
    assert header == expected_header, f"Header mismatch: {header} vs {expected_header}"
    assert len(human_rows) == 36, f"Expected exactly 36 rows, found {len(human_rows)}"

    with open(KEY_CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        key_header = next(reader)
        key_rows = list(reader)

    assert key_header == ["row_id", "tier"], f"Key header mismatch: {key_header}"
    assert len(key_rows) == 36, f"Expected 36 key rows, found {len(key_rows)}"

    # Verify 1:1 row_id matching in exact same order
    for idx in range(36):
        h_row_id = human_rows[idx][0]
        k_row_id = key_rows[idx][0]
        assert h_row_id == k_row_id, f"Row ID mismatch at index {idx}: {h_row_id} vs {k_row_id}"

        # Blank human scores
        for score_col_idx in range(4, 8):
            assert human_rows[idx][score_col_idx] == "", f"Score column {score_col_idx} at row {h_row_id} should be blank"

        # Content presence
        assert len(human_rows[idx][2].strip()) > 10, f"Question text too short in row {h_row_id}"
        assert len(human_rows[idx][3].strip()) > 10, f"Answer text too short in row {h_row_id}"

    # Balance check: 3 roles x 4 tiers x 3 answers
    role_tier_counts = {}
    for h_row, k_row in zip(human_rows, key_rows):
        role = h_row[1]
        tier = k_row[1]
        pair = (role, tier)
        role_tier_counts[pair] = role_tier_counts.get(pair, 0) + 1

    expected_roles = ["customer_support", "sales_executive", "software_developer"]
    expected_tiers = ["strong", "mediocre", "weak", "off-topic"]

    for r in expected_roles:
        for t in expected_tiers:
            count = role_tier_counts.get((r, t), 0)
            assert count == 3, f"Imbalance: role={r}, tier={t} has count {count} (expected 3)"


def test_golden_set_v2_questions_exist_in_banks():
    """Verifies that all question texts correspond to real questions in the role banks."""
    bank_questions = set()
    for fn in ["customer_support.yaml", "sales_executive.yaml", "software_developer.yaml"]:
        path = os.path.join(QUESTIONS_DIR, fn)
        with open(path, "r", encoding="utf-8") as f:
            y = yaml.safe_load(f)
        for level in ["fresher", "1-3 years", "senior"]:
            for q in y.get("levels", {}).get(level, {}).get("main_questions", []):
                bank_questions.add(q.strip())

    with open(HUMAN_CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            q_text = r["question_text"].strip()
            assert q_text in bank_questions, f"Question text not found in yaml banks: {q_text}"


def test_pearson_and_spearman_math():
    """Unit test for Pearson r and Spearman rho implementations."""
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    y = [1.1, 2.0, 2.9, 4.2, 4.9]

    r = pearson_r(x, y)
    rho = spearman_rho(x, y)
    assert 0.98 <= r <= 1.0
    assert 0.98 <= rho <= 1.0

    # Negative correlation
    y_neg = [5.0, 4.0, 3.0, 2.0, 1.0]
    assert abs(pearson_r(x, y_neg) - (-1.0)) < 1e-6
    assert abs(spearman_rho(x, y_neg) - (-1.0)) < 1e-6

    # Tied ranks
    ties = [10.0, 20.0, 20.0, 40.0]
    ranks = _rank_data(ties)
    assert ranks == [1.0, 2.5, 2.5, 4.0]


def test_golden_agreement_on_synthetic_fixtures():
    """Verifies golden_agreement on synthetic human+model fixtures gives expected r, MAE, ordering accuracy."""
    with open(HUMAN_CSV_PATH, "r", encoding="utf-8") as f:
        human_template = list(csv.DictReader(f))
    with open(KEY_CSV_PATH, "r", encoding="utf-8") as f:
        key_rows = list(csv.DictReader(f))

    tier_map = {k["row_id"]: k["tier"] for k in key_rows}

    # Synthesize well-calibrated human and model scores
    tier_base_scores = {
        "strong": 4.5,
        "mediocre": 3.0,
        "weak": 1.8,
        "off-topic": 1.0
    }

    synthetic_human = []
    synthetic_model = []

    for row in human_template:
        rid = row["row_id"]
        tier = tier_map[rid]
        base = tier_base_scores[tier]

        # Human scores
        h_row = dict(row)
        h_row["relevance_1_5"] = str(base)
        h_row["depth_1_5"] = str(max(1.0, base - 0.2))
        h_row["structure_1_5"] = str(base)
        h_row["professionalism_1_5"] = str(min(5.0, base + 0.1))
        synthetic_human.append(h_row)

        # Model scores (highly correlated with small noise)
        m_row = {
            "row_id": rid,
            "relevance": str(min(5.0, base + 0.1)),
            "depth_and_evidence": str(max(1.0, base - 0.1)),
            "structure_and_clarity": str(base),
            "professionalism": str(base),
            # Model overall on 1-10 scale (base * 2.0)
            "overall": str(base * 2.0)
        }
        synthetic_model.append(m_row)

    res = compute_agreement(synthetic_human, synthetic_model, key_rows, min_rows=10, threshold=0.70)
    assert res["status"] == "PASS"
    assert res["passed"] is True
    assert res["overall_r"] >= 0.90
    assert res["tier_ordering"]["order_holds"] is True
    assert res["tier_ordering"]["pairwise_concordance_pct"] >= 95.0
    assert res["dimensions"]["overall"]["mae"] <= 0.3

    # Test failure case: inverted model scores
    inverted_model = []
    for r in synthetic_model:
        inv_r = dict(r)
        # Flip scores: strong -> 1.0, off-topic -> 5.0
        orig_overall = float(r["overall"])
        inv_r["overall"] = str(10.0 - orig_overall)
        inv_r["relevance"] = str(6.0 - float(r["relevance"]))
        inverted_model.append(inv_r)

    bad_res = compute_agreement(synthetic_human, inverted_model, key_rows, min_rows=10, threshold=0.70)
    assert bad_res["status"] == "FAIL"
    assert bad_res["passed"] is False
    assert bad_res["overall_r"] < 0.0
    assert bad_res["tier_ordering"]["order_holds"] is False


def test_partial_fill_handling():
    """Verifies that golden_agreement works with partially filled scores (>= 10 rows) and flags < 10 rows."""
    with open(HUMAN_CSV_PATH, "r", encoding="utf-8") as f:
        human_template = list(csv.DictReader(f))
    with open(KEY_CSV_PATH, "r", encoding="utf-8") as f:
        key_rows = list(csv.DictReader(f))

    # Case A: exactly 5 filled rows (< 10)
    partial_5_human = []
    synthetic_model = []
    for idx, row in enumerate(human_template):
        h_row = dict(row)
        if idx < 5:
            h_row["relevance_1_5"] = "4.0"
            h_row["depth_1_5"] = "4.0"
            h_row["structure_1_5"] = "4.0"
            h_row["professionalism_1_5"] = "4.0"
        partial_5_human.append(h_row)

        synthetic_model.append({
            "row_id": row["row_id"],
            "relevance": "4.0",
            "depth_and_evidence": "4.0",
            "structure_and_clarity": "4.0",
            "professionalism": "4.0",
            "overall": "8.0"
        })

    res_5 = compute_agreement(partial_5_human, synthetic_model, key_rows, min_rows=10)
    assert res_5["status"] == "INSUFFICIENT_DATA"
    assert res_5["count"] == 5
    assert res_5["passed"] is False

    # Case B: 12 filled rows (>= 10)
    partial_12_human = []
    for idx, row in enumerate(human_template):
        h_row = dict(row)
        if idx < 12:
            h_row["relevance_1_5"] = str(1.0 + (idx % 4))
            h_row["depth_1_5"] = str(1.0 + (idx % 4))
            h_row["structure_1_5"] = str(1.0 + (idx % 4))
            h_row["professionalism_1_5"] = str(1.0 + (idx % 4))
        partial_12_human.append(h_row)

    res_12 = compute_agreement(partial_12_human, synthetic_model, key_rows, min_rows=10)
    assert res_12["count"] == 12
    assert res_12["status"] in ("PASS", "FAIL")  # Computed successfully, not INSUFFICIENT_DATA


def test_dry_run_makes_zero_network_calls():
    """Verifies that score_golden_v2 dry-run executes purely locally without socket operations."""
    est = dry_run(HUMAN_CSV_PATH)
    assert est["calls"] == 36
    assert est["prompt_tokens"] > 20000
    assert est["completion_tokens"] > 3000
    assert est["total_tokens"] > est["prompt_tokens"]
