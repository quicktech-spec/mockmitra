import os
import re
import subprocess
import pytest
from backend.interview.evaluator import PerAnswerEvaluator, to_scale_10
from backend.config import load_settings

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUESTION = "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review."

FIXTURES = [
    ("cs_strong", "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour."),
    ("cs_mediocre", "I apologize to the customer for the inconvenience and tell them I will try my best to help them."),
    ("cs_weak", "I don't know, customers are angry all the time, so I just tell them company policy says no refunds and ask them to call back later."),
    ("cs_offtopic", "On weekends, I really enjoy playing cricket with my friends in the park and cooking Italian pasta for dinner.")
]

def get_previous_light_prompt() -> str:
    """Retrieves previous un-shrunk LIGHT_PER_ANSWER_SYSTEM_PROMPT via git show."""
    res = subprocess.run(
        ["git", "show", "8bf40f0~1:backend/interview/prompts.py"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8"
    )
    if res.returncode != 0:
        raise RuntimeError(f"Could not retrieve previous prompts.py: {res.stderr}")
    
    code = res.stdout
    # Extract LIGHT_PER_ANSWER_SYSTEM_PROMPT
    m = re.search(r'LIGHT_PER_ANSWER_SYSTEM_PROMPT\s*=\s*"""(.*?)"""', code, re.DOTALL)
    if not m:
        raise RuntimeError("Could not find LIGHT_PER_ANSWER_SYSTEM_PROMPT in previous prompts.py")
    return m.group(1).strip()

@pytest.mark.live
def test_v07_score_drift_and_bands():
    """
    V07: Evaluator before/after prompt shrink on the 4 fixtures.
    Runs the previous prompt live (via git show) and current prompt live on the same model/provider.
    Asserts every fixture stays in its band and drift <= 1.0.
    """
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)

    try:
        old_prompt_tpl = get_previous_light_prompt()
    except Exception as e:
        pytest.skip(f"Git history unavailable for previous prompt: {e}")

    results = []
    print("\n--- V07 Live Before/After Score Drift Evaluation ---")
    print(f"{'Fixture':<15} | {'Model':<20} | {'Before':<8} | {'After':<8} | {'Change':<8} | {'Band':<12} | {'Result':<6}")
    print("-" * 85)

    for name, text in FIXTURES:
        # 1. Before evaluation (with previous un-shrunk prompt)
        try:
            # Temporarily patch LIGHT_PER_ANSWER_SYSTEM_PROMPT in prompts module
            import backend.interview.prompts as pm
            current_prompt_tpl = pm.LIGHT_PER_ANSWER_SYSTEM_PROMPT
            
            eval_model = getattr(settings, "gemini_fallback_model", "gemini-3.5-flash-lite") if settings.gemini_api_key else getattr(settings, "per_answer_model", "qwen/qwen3.8-27b")
            pm.LIGHT_PER_ANSWER_SYSTEM_PROMPT = old_prompt_tpl
            res_before = evaluator.evaluate_answer(
                role="Customer Support",
                level="1-3 years",
                question=QUESTION,
                answer=text,
                override_model=eval_model,
                allow_fallback=True,
                skip_log=True
            )
            
            # 2. After evaluation (with current shrunk prompt)
            pm.LIGHT_PER_ANSWER_SYSTEM_PROMPT = current_prompt_tpl
            res_after = evaluator.evaluate_answer(
                role="Customer Support",
                level="1-3 years",
                question=QUESTION,
                answer=text,
                override_model=eval_model,
                allow_fallback=True
            )

            # Ensure strict model match between before and after evaluations
            if res_before.model_used != res_after.model_used:
                pm.LIGHT_PER_ANSWER_SYSTEM_PROMPT = old_prompt_tpl
                res_before = evaluator.evaluate_answer(
                    role="Customer Support",
                    level="1-3 years",
                    question=QUESTION,
                    answer=text,
                    override_model=res_after.model_used,
                    allow_fallback=True
                )
        except Exception as e:
            err_str = str(e)
            if "429" in err_str or "rate limit" in err_str.lower() or "quota" in err_str.lower():
                pytest.skip(f"Provider rate limited during V07 evaluation: {err_str}")
            raise
        finally:
            import backend.interview.prompts as pm
            pm.LIGHT_PER_ANSWER_SYSTEM_PROMPT = current_prompt_tpl

        s_before = round((
            (to_scale_10(res_before.scores.relevance, is_likert=True) or 0.0) +
            (to_scale_10(res_before.scores.depth_and_evidence, is_likert=True) or 0.0) +
            (to_scale_10(res_before.scores.structure_and_clarity, is_likert=True) or 0.0) +
            (to_scale_10(res_before.scores.professionalism, is_likert=True) or 0.0)
        ) / 4.0, 1)

        s_after = round((
            (to_scale_10(res_after.scores.relevance, is_likert=True) or 0.0) +
            (to_scale_10(res_after.scores.depth_and_evidence, is_likert=True) or 0.0) +
            (to_scale_10(res_after.scores.structure_and_clarity, is_likert=True) or 0.0) +
            (to_scale_10(res_after.scores.professionalism, is_likert=True) or 0.0)
        ) / 4.0, 1)

        diff = round(abs(s_after - s_before), 1)
        model_used = res_after.model_used

        # Check bands
        if name == "cs_strong":
            in_band = s_after >= 6.0 and s_before >= 6.0
            band_desc = ">= 6.0"
        elif name == "cs_mediocre":
            in_band = (2.0 <= s_after <= 6.5) and (2.0 <= s_before <= 6.5)
            band_desc = "2.0 - 6.5"
        elif name == "cs_weak":
            in_band = s_after <= 2.0 and s_before <= 2.0
            band_desc = "<= 2.0"
        else: # cs_offtopic
            in_band = s_after <= 2.0 and s_before <= 2.0
            band_desc = "<= 2.0"

        passed = in_band and (diff <= 1.0)
        status_str = "PASS" if passed else "FAIL"
        print(f"{name:<15} | {model_used:<20} | {s_before:<8.1f} | {s_after:<8.1f} | {diff:<8.1f} | {band_desc:<12} | {status_str}")

        assert in_band, f"{name} outside target band {band_desc} (before {s_before}, after {s_after})"
        assert diff <= 1.0, f"{name} drift {diff} exceeds 1.0 (before {s_before}, after {s_after})"

    print("-" * 85)
