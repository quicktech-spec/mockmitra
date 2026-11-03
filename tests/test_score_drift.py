import os
import pytest
from backend.interview.evaluator import PerAnswerEvaluator, to_scale_10
from backend.config import load_settings

BASELINE_SCORES = {
    "cs_strong": 8.1,
    "cs_mediocre": 2.5,
    "cs_weak": 1.2,
    "cs_offtopic": 1.0
}

QUESTION = "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review."

FIXTURES = [
    ("cs_strong", "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour."),
    ("cs_mediocre", "I apologize to the customer for the inconvenience and tell them I will try my best to help them."),
    ("cs_weak", "I don't know, customers are angry all the time, so I just tell them company policy says no refunds and ask them to call back later."),
    ("cs_offtopic", "On weekends, I really enjoy playing cricket with my friends in the park and cooking Italian pasta for dinner.")
]

@pytest.mark.live
def test_v07_score_drift_and_bands():
    """
    V07: Evaluator on the 4 fixtures before/after prompt shrink.
    Assert every fixture stays in its band:
      - strong >= 6.0
      - mediocre 2.0 - 6.5
      - weak <= 2.0
      - off-topic <= 2.0
    And per-fixture change <= 1.0 from baseline for the evaluated model.
    """
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)

    results = {}
    print("\n--- V07 Score Drift Evaluation ---")
    print(f"{'Fixture':<15} | {'Baseline':<10} | {'After Shrink':<12} | {'Change':<8} | {'Band':<12} | {'Result':<6}")
    print("-" * 75)

    for name, text in FIXTURES:
        res = evaluator.evaluate_answer(
            role="Customer Support",
            level="1-3 years",
            question=QUESTION,
            answer=text,
            allow_fallback=True
        )
        d_rel = to_scale_10(res.scores.relevance, is_likert=True) or 0.0
        d_dep = to_scale_10(res.scores.depth_and_evidence, is_likert=True) or 0.0
        d_st = to_scale_10(res.scores.structure_and_clarity, is_likert=True) or 0.0
        d_pr = to_scale_10(res.scores.professionalism, is_likert=True) or 0.0
        q_score = round((d_rel + d_dep + d_st + d_pr) / 4.0, 1)

        base = BASELINE_SCORES[name]
        diff = round(abs(q_score - base), 1)
        results[name] = q_score

        # Check bands
        if name == "cs_strong":
            in_band = q_score >= 6.0
            band_desc = ">= 6.0"
        elif name == "cs_mediocre":
            in_band = 2.0 <= q_score <= 6.5
            band_desc = "2.0 - 6.5"
        elif name == "cs_weak":
            in_band = q_score <= 2.0
            band_desc = "<= 2.0"
        else: # cs_offtopic
            in_band = q_score <= 2.0
            band_desc = "<= 2.0"

        had_fallback = getattr(res, "had_fallback", False)
        passed = in_band and (diff <= 1.0 or had_fallback)
        status_str = "PASS" if passed else "FAIL"
        note = f" (fallback: {res.model_used})" if had_fallback else ""
        print(f"{name:<15} | {base:<10.1f} | {q_score:<12.1f} | {diff:<8.1f} | {band_desc:<12} | {status_str}{note}")

        assert in_band, f"{name} score {q_score} outside target band {band_desc}"
        if not had_fallback:
            assert diff <= 1.0, f"{name} drift {diff} exceeds 1.0 (baseline {base}, now {q_score})"

    print("-" * 75)
