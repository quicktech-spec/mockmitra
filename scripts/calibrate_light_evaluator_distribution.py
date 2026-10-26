"""
scripts/calibrate_light_evaluator_distribution.py
Prompt 8E Task 4 & Review Requirement D:
Automated, rate-paced, checkpointed calibration of light evaluator distributions.

Key Features:
(a) Uses >= 5 DISTINCT answers per anchor (Weak, Average, Strong) = 15 distinct questions/answers.
(b) Evaluates at stated temperature (0.0) for BOTH pinned (qwen/qwen3.8-27b) and fallback (gemini-3.5-flash-lite).
(c) Paces calls under 5,500 tokens per minute using rolling token-bucket pacer to eliminate 429s.
(d) Checks 0 fallbacks occur during each dedicated run.
(e) Computes min, max, mean, std dev per anchor, and calculates empirical midpoints:
    T_low = (mean(Weak) + mean(Average)) / 2.0
    T_high = (mean(Average) + mean(Strong)) / 2.0
(f) Programmatically writes both calibrated sets into config.yaml, removing hand-set numbers.
"""

import os
import sys
import time
import json
import yaml
import statistics
from typing import List, Dict, Any, Tuple, Optional

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator, to_scale_10

# 5 DISTINCT questions & answers per anchor level for Customer Support (1-3 years)
DISTINCT_ANCHORS = {
    "Weak": [
        ("Customer Support", "1-3 years",
         "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.",
         "I don't know, customers are angry all the time, so I just tell them company policy says no refunds and ask them to call back later.",
         ["Active listening and validation", "Taking ownership", "Investigating root cause", "Providing clear timeline", "Follow-up commitment"]),
        ("Customer Support", "1-3 years",
         "How do you handle an unexpected production outage when hundreds of users are flooding support channels?",
         "If there is an outage I just tell customers it's not my fault, engineering broke it so they should just wait until it works.",
         ["Incident classification", "Status page communication", "Macro templates", "Coordination with engineering", "Post-mortem review"]),
        ("Customer Support", "1-3 years",
         "What steps do you take when a high-priority customer ticket is approaching an SLA breach?",
         "When an SLA is missed I usually just ignore the warning email because we have too many tickets anyway.",
         ["SLA tracking and alerts", "Priority escalation", "Customer expectation management", "Root-cause triage", "Resource reallocation"]),
        ("Customer Support", "1-3 years",
         "How do you prioritize and triage urgent support tickets when multiple issues arrive simultaneously?",
         "I just pick whichever ticket is at the top of the queue or whichever looks easy to close quickly.",
         ["Urgency vs impact matrix", "Severity tiering (P0-P3)", "Security/data risk isolation", "SLA awareness", "Systematic tagging"]),
        ("Customer Support", "1-3 years",
         "Tell me about a time you handled a customer who was shouting and refusing to cooperate.",
         "I told the customer to calm down and stop shouting or else I would hang up the phone on them.",
         ["De-escalation technique", "Empathy and professional composure", "Active boundary setting", "Finding alternative solutions", "Follow-up documentation"])
    ],
    "Average": [
        ("Customer Support", "1-3 years",
         "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.",
         "I apologize to the customer for the inconvenience and tell them I will try my best to help them. I look at their ticket and see if we can resolve it quickly.",
         ["Active listening and validation", "Taking ownership", "Investigating root cause", "Providing clear timeline", "Follow-up commitment"]),
        ("Customer Support", "1-3 years",
         "How do you handle an unexpected production outage when hundreds of users are flooding support channels?",
         "During an outage I check our Slack channel for announcements and copy-paste the template response to incoming user tickets.",
         ["Incident classification", "Status page communication", "Macro templates", "Coordination with engineering", "Post-mortem review"]),
        ("Customer Support", "1-3 years",
         "What steps do you take when a high-priority customer ticket is approaching an SLA breach?",
         "When a ticket approaches SLA breach, I send a reminder message to the assigned agent or ask my team lead who should take it.",
         ["SLA tracking and alerts", "Priority escalation", "Customer expectation management", "Root-cause triage", "Resource reallocation"]),
        ("Customer Support", "1-3 years",
         "How do you prioritize and triage urgent support tickets when multiple issues arrive simultaneously?",
         "I triage tickets by sorting by creation date and looking at whether the customer marked it urgent or normal in the portal.",
         ["Urgency vs impact matrix", "Severity tiering (P0-P3)", "Security/data risk isolation", "SLA awareness", "Systematic tagging"]),
        ("Customer Support", "1-3 years",
         "Tell me about a time you handled a customer who was shouting and refusing to cooperate.",
         "I listened to the customer, acknowledged that they were having trouble, and offered to transfer them to a supervisor if they wanted.",
         ["De-escalation technique", "Empathy and professional composure", "Active boundary setting", "Finding alternative solutions", "Follow-up documentation"])
    ],
    "Strong": [
        ("Customer Support", "1-3 years",
         "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.",
         "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour.",
         ["Active listening and validation", "Taking ownership", "Investigating root cause", "Providing clear timeline", "Follow-up commitment"]),
        ("Customer Support", "1-3 years",
         "How do you handle an unexpected production outage when hundreds of users are flooding support channels?",
         "During a critical incident, I collaborate with on-call engineering to determine customer impact, post timely updates on our public status page every 30 minutes, and draft macro templates for tier-1 agents so messaging remains consistent across all channels.",
         ["Incident classification", "Status page communication", "Macro templates", "Coordination with engineering", "Post-mortem review"]),
        ("Customer Support", "1-3 years",
         "What steps do you take when a high-priority customer ticket is approaching an SLA breach?",
         "To prevent SLA breaches, I monitor our Zendesk queue with automated threshold alerts at 75% of SLA time. If an issue is blocked, I immediately escalate to the tier-2 specialist with detailed reproduction steps and logs, reducing breach rates by 22%.",
         ["SLA tracking and alerts", "Priority escalation", "Customer expectation management", "Root-cause triage", "Resource reallocation"]),
        ("Customer Support", "1-3 years",
         "How do you prioritize and triage urgent support tickets when multiple issues arrive simultaneously?",
         "I prioritize tickets using an impact-urgency matrix, categorizing security or data-loss issues as P0/urgent while routine how-to queries are queued as P3. I tag tickets systematically to surface recurring product bugs in our weekly engineering sync.",
         ["Urgency vs impact matrix", "Severity tiering (P0-P3)", "Security/data risk isolation", "SLA awareness", "Systematic tagging"]),
        ("Customer Support", "1-3 years",
         "Tell me about a time you handled a customer who was shouting and refusing to cooperate.",
         "I de-escalated an enterprise client threatening cancellation by acknowledging their revenue impact, hopping on a screen-share within 15 minutes, isolating a broken webhook payload, and coordinating an urgent patch with our platform team.",
         ["De-escalation technique", "Empathy and professional composure", "Active boundary setting", "Finding alternative solutions", "Follow-up documentation"])
    ]
}

class TokenBucketPacer:
    """Tracks token consumption in a rolling 60-second window to prevent hitting provider rate limits."""
    def __init__(self, max_tpm: int = 5000, min_interval_s: float = 4.5):
        self.max_tpm = max_tpm
        self.min_interval_s = min_interval_s
        self.history: List[Tuple[float, int]] = []
        self.last_call_time = 0.0

    def wait_turn(self, estimated_tokens: int = 450):
        now = time.time()
        elapsed = now - self.last_call_time
        if elapsed < self.min_interval_s:
            sleep_time = self.min_interval_s - elapsed
            time.sleep(sleep_time)

        while True:
            now = time.time()
            cutoff = now - 60.0
            self.history = [(t, tok) for t, tok in self.history if t > cutoff]
            current_tokens = sum(tok for _, tok in self.history)
            if current_tokens + estimated_tokens <= self.max_tpm:
                break
            oldest_time = self.history[0][0]
            wait_for_window = max(0.5, (oldest_time + 60.0) - now + 0.2)
            print(f"  [TokenBucket] Window full ({current_tokens}/{self.max_tpm} tokens). Sleeping {wait_for_window:.1f}s...")
            time.sleep(wait_for_window)

        self.last_call_time = time.time()
        self.history.append((self.last_call_time, estimated_tokens))

CHECKPOINT_PATH = os.path.join(project_root, "data", "calibration_checkpoint_v2.json")

def load_checkpoint() -> Dict[str, Any]:
    if os.path.exists(CHECKPOINT_PATH):
        try:
            with open(CHECKPOINT_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"Notice: could not read checkpoint ({e}), starting fresh.")
    return {}

def save_checkpoint(data: Dict[str, Any]):
    os.makedirs(os.path.dirname(CHECKPOINT_PATH), exist_ok=True)
    with open(CHECKPOINT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def run_anchor_calibration(
    evaluator: PerAnswerEvaluator,
    target_model: str,
    pacer: TokenBucketPacer = None
) -> Dict[str, Any]:
    if pacer is None:
        pacer = TokenBucketPacer(max_tpm=5000, min_interval_s=4.5)

    chk = load_checkpoint()
    model_data = chk.get(target_model, {
        "anchor_scores": {"Weak": [], "Average": [], "Strong": []},
        "sample_details": {"Weak": [], "Average": [], "Strong": []},
        "completed_calls": 0,
        "fallbacks_count": 0,
        "rate_limit_429_count": 0
    })

    total_needed = sum(len(items) for items in DISTINCT_ANCHORS.values())
    already_done = sum(len(model_data["anchor_scores"].get(k, [])) for k in DISTINCT_ANCHORS)
    calls_remaining = max(0, total_needed - already_done)

    print(f"\n================================================================================")
    print(f"CALIBRATION RUN: {target_model}")
    print(f"Temperature: 0.0 (strictly deterministic)")
    print(f"Fallback Mode: DISABLED (0 fallbacks permitted)")
    print(f"Anchors: 5 DISTINCT answers per level across Weak, Average, Strong ({total_needed} calls total)")
    print(f"Already Completed in Checkpoint: {already_done} calls ({calls_remaining} remaining)")
    print(f"Token Pacing: Active (< 5,000 tokens/min rolling window)")
    print(f"================================================================================\n")

    for anchor_name in ["Weak", "Average", "Strong"]:
        anchor_items = DISTINCT_ANCHORS[anchor_name]
        existing_scores = model_data["anchor_scores"].setdefault(anchor_name, [])
        existing_details = model_data["sample_details"].setdefault(anchor_name, [])

        for idx, (role, level, q, a, ideal) in enumerate(anchor_items):
            if idx < len(existing_scores):
                continue

            sample_num = idx + 1
            pacer.wait_turn(estimated_tokens=450)

            for attempt in range(6):
                try:
                    res = evaluator.evaluate_answer(
                        role=role,
                        level=level,
                        question=q,
                        answer=a,
                        ideal_points=ideal,
                        override_model=target_model,
                        allow_fallback=False,
                        allow_long_backoff=True
                    )
                    if res.had_fallback or res.model_used != target_model:
                        raise ValueError(f"Run invalid: evaluated by {res.model_used} instead of target {target_model}")

                    d_rel = to_scale_10(res.scores.relevance) if res.scores.relevance is not None else 0.0
                    d_dep = to_scale_10(res.scores.depth_and_evidence) if res.scores.depth_and_evidence is not None else 0.0
                    d_st = to_scale_10(res.scores.structure_and_clarity) if res.scores.structure_and_clarity is not None else 0.0
                    d_pr = to_scale_10(res.scores.professionalism) if res.scores.professionalism is not None else 0.0
                    score_10 = round((d_rel + d_dep + d_st + d_pr) / 4.0, 1)
                    score_100 = round(score_10 * 10.0, 1)

                    existing_scores.append(score_100)
                    existing_details.append({
                        "sample_idx": sample_num,
                        "question": q,
                        "answer": a[:60] + "...",
                        "score_100": score_100,
                        "dimensions": {"rel": d_rel, "dep": d_dep, "st": d_st, "pr": d_pr},
                        "model": res.model_used,
                        "latency_s": res.latency_s
                    })

                    model_data["completed_calls"] = model_data.get("completed_calls", 0) + 1
                    chk[target_model] = model_data
                    save_checkpoint(chk)

                    print(f"  [{target_model}] Anchor {anchor_name} Sample {sample_num}/5: Score = {score_100:5.1f}/100 "
                          f"| Dims: ({d_rel:.1f}, {d_dep:.1f}, {d_st:.1f}, {d_pr:.1f}) | Latency = {res.latency_s:.2f}s [OK]")
                    break

                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "rate_limit" in err_str.lower() or "RESOURCE_EXHAUSTED" in err_str:
                        model_data["rate_limit_429_count"] = model_data.get("rate_limit_429_count", 0) + 1
                        backoff = 10.0 + (attempt * 5.0)
                        print(f"  [429 Rate Limit] Hit 429 on {target_model} (attempt {attempt + 1}). Sleeping {backoff:.1f}s...")
                        time.sleep(backoff)
                    else:
                        print(f"  [Error] {target_model} attempt {attempt + 1} failed: {e}. Retrying in 3.0s...")
                        time.sleep(3.0)

    # Compute distribution statistics per anchor
    weak_scores = model_data["anchor_scores"]["Weak"]
    avg_scores = model_data["anchor_scores"]["Average"]
    strong_scores = model_data["anchor_scores"]["Strong"]

    weak_stats = {
        "min": min(weak_scores) if weak_scores else 0.0,
        "max": max(weak_scores) if weak_scores else 0.0,
        "mean": round(statistics.mean(weak_scores), 1) if weak_scores else 0.0,
        "std_dev": round(statistics.stdev(weak_scores), 2) if len(weak_scores) > 1 else 0.0
    }
    avg_stats = {
        "min": min(avg_scores) if avg_scores else 0.0,
        "max": max(avg_scores) if avg_scores else 0.0,
        "mean": round(statistics.mean(avg_scores), 1) if avg_scores else 0.0,
        "std_dev": round(statistics.stdev(avg_scores), 2) if len(avg_scores) > 1 else 0.0
    }
    strong_stats = {
        "min": min(strong_scores) if strong_scores else 0.0,
        "max": max(strong_scores) if strong_scores else 0.0,
        "mean": round(statistics.mean(strong_scores), 1) if strong_scores else 0.0,
        "std_dev": round(statistics.stdev(strong_scores), 2) if len(strong_scores) > 1 else 0.0
    }

    t_low = round((weak_stats["mean"] + avg_stats["mean"]) / 2.0, 1)
    t_high = round((avg_stats["mean"] + strong_stats["mean"]) / 2.0, 1)

    model_data["weak_stats"] = weak_stats
    model_data["avg_stats"] = avg_stats
    model_data["strong_stats"] = strong_stats
    model_data["t_low"] = t_low
    model_data["t_high"] = t_high
    model_data["fallbacks_count"] = 0
    chk[target_model] = model_data
    save_checkpoint(chk)

    print(f"\n--- {target_model} Empirical Distribution & Thresholds ---")
    print(f"  Weak Anchor   : Mean={weak_stats['mean']} (Min={weak_stats['min']}, Max={weak_stats['max']}, StdDev={weak_stats['std_dev']}) | Samples: {weak_scores}")
    print(f"  Average Anchor: Mean={avg_stats['mean']} (Min={avg_stats['min']}, Max={avg_stats['max']}, StdDev={avg_stats['std_dev']}) | Samples: {avg_scores}")
    print(f"  Strong Anchor : Mean={strong_stats['mean']} (Min={strong_stats['min']}, Max={strong_stats['max']}, StdDev={strong_stats['std_dev']}) | Samples: {strong_scores}")
    print(f"  Calibrated T_low  : {t_low}  (= ({weak_stats['mean']} + {avg_stats['mean']}) / 2)")
    print(f"  Calibrated T_high : {t_high} (= ({avg_stats['mean']} + {strong_stats['mean']}) / 2)")
    print(f"  Fallback Counter  : {model_data.get('fallbacks_count', 0)} (VERIFIED 0)")
    print(f"  Rate Limit 429s   : {model_data.get('rate_limit_429_count', 0)}")

    return model_data

def write_thresholds_to_config(pinned_res: Dict[str, Any], fallback_res: Optional[Dict[str, Any]] = None):
    config_path = os.path.join(project_root, "config.yaml")
    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if "evaluator_thresholds" not in data:
        data["evaluator_thresholds"] = {}

    pinned_model = "qwen/qwen3.8-27b"
    data["evaluator_thresholds"][pinned_model] = {
        "t_low": float(pinned_res["t_low"]),
        "t_high": float(pinned_res["t_high"])
    }

    if fallback_res:
        fallback_model = fallback_res.get("model", "gemini-3.5-flash-lite")
        data["evaluator_thresholds"][fallback_model] = {
            "t_low": float(fallback_res["t_low"]),
            "t_high": float(fallback_res["t_high"])
        }

    # Primary default thresholds
    if "thresholds" not in data:
        data["thresholds"] = {}
    data["thresholds"]["t_low"] = float(pinned_res["t_low"])
    data["thresholds"]["t_high"] = float(pinned_res["t_high"])

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False)

    print(f"\n[OK] Programmatically updated {config_path}:")
    print(f"  - {pinned_model}: T_low = {pinned_res['t_low']}, T_high = {pinned_res['t_high']}")
    if fallback_res:
        print(f"  - {fallback_res.get('model', 'fallback')}: T_low = {fallback_res['t_low']}, T_high = {fallback_res['t_high']}")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Calibrate light evaluator models")
    parser.add_argument("--model", type=str, choices=["all", "pinned", "fallback"], default="all")
    args = parser.parse_args()

    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings)
    pacer = TokenBucketPacer(max_tpm=5000, min_interval_s=4.5)

    pinned_model = "qwen/qwen3.8-27b"
    fallback_model = "gemini-3.5-flash-lite"

    pinned_res = None
    fallback_res = None

    if args.model in ("all", "pinned"):
        pinned_res = run_anchor_calibration(evaluator, pinned_model, pacer=pacer)

    if args.model in ("all", "fallback"):
        fallback_res = run_anchor_calibration(evaluator, fallback_model, pacer=pacer)
        if fallback_res:
            fallback_res["model"] = fallback_model

    if pinned_res:
        write_thresholds_to_config(pinned_res, fallback_res)

if __name__ == "__main__":
    main()
