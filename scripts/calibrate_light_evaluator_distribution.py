"""
calibrate_light_evaluator_distribution.py
Prompt 8E Task 4: Scoring Consistency & Separate Model Calibration.

Collects scores separately for:
1. Pinned model: qwen/qwen3.8-27b (fallback DISABLED)
2. Fallback model: gemini-3.5-flash-lite (pinned DISABLED)

Evaluates:
- 3 Anchors (Weak, Average, Strong) x 3 runs each
- 20 Mixed candidate answers x 3 runs each

Paces calls to respect rate limits, retries strictly with exponential backoff on 429,
prints both empirical distributions, mean difference, and Pearson correlation,
and writes calibrated thresholds to config.yaml under evaluator_thresholds.
"""

import os
import sys
import time
import json
import math
import yaml
import statistics
from typing import List, Dict, Any, Tuple

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

# 3 Anchors
ANCHORS = [
    ("Weak", "Software Developer", "1-3 years", 
     "Describe a time you noticed a severe database performance issue or slow query. What tools and indexing strategies did you use to optimize it?",
     "Restarted database.",
     ["Analyzes execution plan using EXPLAIN", "Identifies missing indexes", "Creates B-tree or composite index"]),
    
    ("Average", "Software Developer", "1-3 years",
     "Describe a time you noticed a severe database performance issue or slow query. What tools and indexing strategies did you use to optimize it?",
     "We had a slow query in our app so I looked at the database query log. I found missing indexes on the foreign key column and added an index which made it faster.",
     ["Analyzes execution plan using EXPLAIN", "Identifies missing indexes", "Creates B-tree or composite index"]),
     
    ("Strong", "Software Developer", "1-3 years",
     "Describe a time you noticed a severe database performance issue or slow query. What tools and indexing strategies did you use to optimize it?",
     "Our analytics query on a 15-million row orders table was timing out at 4.2 seconds. I analyzed the execution plan using EXPLAIN ANALYZE, identified a sequential scan, and created a composite B-tree index on (user_id, status, created_at). This reduced query latency from 4200ms to 28ms—a 99% improvement.",
     ["Analyzes execution plan using EXPLAIN", "Identifies missing indexes", "Creates B-tree or composite index"])
]

# 20 Mixed Answers across roles & seniorities
MIXED_20 = [
    ("Software Developer", "fresher", "What is an index in SQL?", "An index speeds up SELECT queries by creating a B-tree search structure.", ["Speeds up queries", "B-tree data structure"]),
    ("Software Developer", "1-3 years", "How do you handle race conditions?", "We use Redis distributed locks with a redlock algorithm and database row-level locking.", ["Distributed locks", "Row-level locking"]),
    ("Sales Executive", "fresher", "How do you introduce our SaaS product?", "I give a 30-second pitch focusing on how we save companies 10 hours a week on manual billing.", ["Value proposition", "Time savings"]),
    ("Sales Executive", "senior", "How do you negotiate a large enterprise renewal?", "I review their annual usage metrics to highlight ROI, identify unutilized licenses, and offer a multi-year discount.", ["Usage metrics", "Multi-year incentive"]),
    ("Software Developer", "fresher", "What is CORS?", "CORS is Cross-Origin Resource Sharing. It is a browser mechanism allowing access to resources on another domain.", ["Cross-origin mechanism", "Browser security"]),
    ("Software Developer", "1-3 years", "Explain microservices vs monolith.", "Monolith is a single deployable unit. Microservices split services by domain with independent databases and deployment.", ["Single unit vs distributed", "Independent deployment"]),
    ("Sales Executive", "1-3 years", "How do you handle a competitor discount?", "I highlight our SLA guarantee and 24/7 dedicated support which the cheaper competitor lacks.", ["Differentiates on SLA", "Avoids pure price matching"]),
    ("Software Developer", "senior", "Explain database sharding.", "Sharding partitions data horizontally across multiple database nodes using a shard key like user_id.", ["Horizontal partitioning", "Shard key"]),
    ("Software Developer", "fresher", "What is a REST API?", "REST uses HTTP methods like GET, POST, PUT, DELETE for stateless client-server communication.", ["HTTP methods", "Stateless communication"]),
    ("Sales Executive", "fresher", "What is B2B sales?", "B2B sales is business to business selling products or services to companies instead of consumers.", ["Enterprise focus", "Longer sales cycles"]),
    ("Software Developer", "1-3 years", "What is Docker?", "Docker packages code and dependencies into containers so applications run consistently anywhere.", ["Containerization", "Consistent environment"]),
    ("Sales Executive", "1-3 years", "How do you close a qualified lead?", "I establish urgent timelines, address remaining stakeholder questions, and send the order form with clear sign-off milestones.", ["Urgency and milestones", "Addresses objections"]),
    ("Software Developer", "fresher", "What is Git?", "Git is a distributed version control system for tracking source code changes across branches.", ["Version control", "Branch tracking"]),
    ("Software Developer", "senior", "How do you design for zero downtime deployments?", "We use blue-green deployments or Kubernetes rolling updates with health check probes.", ["Rolling updates / blue-green", "Health check probes"]),
    ("Sales Executive", "senior", "How do you build a pipeline in a new market?", "I map out the top 100 enterprise accounts, research key VP stakeholders, and initiate multi-touch outreach.", ["Account mapping", "Multi-touch prospecting"]),
    ("Software Developer", "1-3 years", "Explain asynchronous tasks in Python.", "We offload long-running tasks like email sending or PDF generation to Celery workers using RabbitMQ.", ["Background worker queue", "Task offloading"]),
    ("Software Developer", "fresher", "What is an API gateway?", "An API gateway acts as a reverse proxy, handling authentication, routing, and rate limiting.", ["Reverse proxy", "Auth and rate limiting"]),
    ("Sales Executive", "fresher", "What does CRM stand for and why is it used?", "Customer Relationship Management. It tracks customer leads, interactions, and sales stages.", ["Lead tracking", "Sales pipeline visibility"]),
    ("Software Developer", "senior", "How do you handle catastrophic database recovery?", "We take automated daily snapshots with point-in-time WAL archiving to S3, testing restores quarterly.", ["Point-in-time recovery", "Drill and testing"]),
    ("Sales Executive", "1-3 years", "How do you re-engage cold accounts?", "I share relevant industry benchmark reports showing recent market trends to provide value before pitching.", ["Value-first outreach", "Market insights"])
]

def pearson_correlation(x: List[float], y: List[float]) -> float:
    if len(x) != len(y) or len(x) < 2:
        return 0.0
    mean_x = statistics.mean(x)
    mean_y = statistics.mean(y)
    num = sum((a - mean_x) * (b - mean_y) for a, b in zip(x, y))
    den_x = math.sqrt(sum((a - mean_x) ** 2 for a in x))
    den_y = math.sqrt(sum((b - mean_y) ** 2 for b in y))
    if den_x * den_y == 0:
        return 0.0
    return num / (den_x * den_y)

def run_model_calibration(evaluator: PerAnswerEvaluator, target_model: str, pace_s: float = 0.5) -> Dict[str, Any]:
    print(f"\n{'=' * 80}")
    print(f"CALIBRATING TARGET MODEL: {target_model} (FALLBACK DISABLED)")
    print(f"{'=' * 80}")

    anchor_scores = {"Weak": [], "Average": [], "Strong": []}
    item_means = []
    all_scores = []
    rate_limit_429_count = 0

    # 1. Evaluate 3 Anchors (3 runs each)
    print(f"\n--- Running 3 Anchors with {target_model} ---")
    for name, role, level, q, a, ideal in ANCHORS:
        for r in range(1, 4):
            for retry in range(6):
                try:
                    res = evaluator.evaluate_answer(
                        role, level, q, a,
                        ideal_points=ideal,
                        override_model=target_model,
                        allow_fallback=False
                    )
                    if res.had_fallback or res.model_used != target_model:
                        raise ValueError(f"Run invalid: evaluated by {res.model_used} instead of {target_model}")
                    score = float(res.scores.overall) if res.scores.overall is not None else 0.0
                    anchor_scores[name].append(score)
                    all_scores.append(score)
                    print(f"  Anchor [{name}] Run {r}: Score = {score:5.1f} | Latency = {res.latency_s:.2f}s | Model = {res.model_used}")
                    break
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                        rate_limit_429_count += 1
                        backoff = 10.0 + (retry * 5.0)
                        print(f"  [429 Rate Limit] Pinned model {target_model} hit 429. Backing off {backoff:.1f}s...")
                        time.sleep(backoff)
                    else:
                        print(f"  Error on Anchor [{name}] Run {r} (retry {retry}): {e}")
                        time.sleep(2.0)
            time.sleep(pace_s)

    # 2. Evaluate 20 Mixed Answers (3 runs each)
    print(f"\n--- Running 20 Mixed Answers with {target_model} ---")
    for i, (role, level, q, a, ideal) in enumerate(MIXED_20, start=1):
        item_runs = []
        for r in range(1, 4):
            for retry in range(6):
                try:
                    res = evaluator.evaluate_answer(
                        role, level, q, a,
                        ideal_points=ideal,
                        override_model=target_model,
                        allow_fallback=False
                    )
                    if res.had_fallback or res.model_used != target_model:
                        raise ValueError(f"Run invalid: evaluated by {res.model_used} instead of {target_model}")
                    score = float(res.scores.overall) if res.scores.overall is not None else 0.0
                    item_runs.append(score)
                    all_scores.append(score)
                    break
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                        rate_limit_429_count += 1
                        backoff = 10.0 + (retry * 5.0)
                        print(f"  [429 Rate Limit] Item {i} Run {r} hit 429. Backing off {backoff:.1f}s...")
                        time.sleep(backoff)
                    else:
                        print(f"  Error on Item {i} Run {r} (retry {retry}): {e}")
                        time.sleep(2.0)
            time.sleep(pace_s)
        mean_s = statistics.mean(item_runs) if item_runs else 0.0
        item_means.append(mean_s)
        print(f"  Item {i:02d}/20: Runs={[round(s, 1) for s in item_runs]} | Mean={mean_s:5.1f} | Q: {q[:30]}...")

    # Statistics
    weak_max = max(anchor_scores["Weak"]) if anchor_scores["Weak"] else 0.0
    avg_min = min(anchor_scores["Average"]) if anchor_scores["Average"] else 0.0
    avg_max = max(anchor_scores["Average"]) if anchor_scores["Average"] else 0.0
    strong_min = min(anchor_scores["Strong"]) if anchor_scores["Strong"] else 0.0

    t_low = round((weak_max + avg_min) / 2.0, 1)
    t_high = round((avg_max + strong_min) / 2.0, 1)

    return {
        "model": target_model,
        "anchor_scores": anchor_scores,
        "item_means": item_means,
        "all_scores": all_scores,
        "rate_limit_429_count": rate_limit_429_count,
        "t_low": t_low,
        "t_high": t_high,
        "mean": statistics.mean(all_scores) if all_scores else 0.0,
        "median": statistics.median(all_scores) if all_scores else 0.0,
        "stddev": statistics.stdev(all_scores) if len(all_scores) > 1 else 0.0
    }

def print_distribution_summary(res: Dict[str, Any]):
    m = res["model"]
    print(f"\n--- Distribution for {m} ---")
    print(f"  Total Calls Evaluated: {len(res['all_scores'])}")
    print(f"  Total 429 Rate Limits Hit: {res['rate_limit_429_count']}")
    print(f"  Weak Anchor:   Min={min(res['anchor_scores']['Weak']):.1f}, Max={max(res['anchor_scores']['Weak']):.1f}, Mean={statistics.mean(res['anchor_scores']['Weak']):.1f}")
    print(f"  Average Anchor: Min={min(res['anchor_scores']['Average']):.1f}, Max={max(res['anchor_scores']['Average']):.1f}, Mean={statistics.mean(res['anchor_scores']['Average']):.1f}")
    print(f"  Strong Anchor:  Min={min(res['anchor_scores']['Strong']):.1f}, Max={max(res['anchor_scores']['Strong']):.1f}, Mean={statistics.mean(res['anchor_scores']['Strong']):.1f}")
    print(f"  Overall Population Mean: {res['mean']:.1f} | Median: {res['median']:.1f} | StdDev: {res['stddev']:.2f}")
    print(f"  Calibrated Thresholds -> T_low = {res['t_low']} | T_high = {res['t_high']}")

def update_config_thresholds(pinned_res: Dict[str, Any], fallback_res: Dict[str, Any]):
    config_path = os.path.join(project_root, "config.yaml")
    if not os.path.exists(config_path):
        print(f"config.yaml not found at {config_path}")
        return

    with open(config_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    if "evaluator_thresholds" not in data:
        data["evaluator_thresholds"] = {}

    data["evaluator_thresholds"][pinned_res["model"]] = {
        "t_low": float(pinned_res["t_low"]),
        "t_high": float(pinned_res["t_high"])
    }
    data["evaluator_thresholds"][fallback_res["model"]] = {
        "t_low": float(fallback_res["t_low"]),
        "t_high": float(fallback_res["t_high"])
    }

    # Primary default thresholds set to pinned model
    if "thresholds" not in data:
        data["thresholds"] = {}
    data["thresholds"]["t_low"] = float(pinned_res["t_low"])
    data["thresholds"]["t_high"] = float(pinned_res["t_high"])

    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f, default_flow_style=False, sort_keys=False)
    print(f"\n[OK] Updated config.yaml with calibrated thresholds for {pinned_res['model']} and {fallback_res['model']}.")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Calibrate light evaluator models")
    parser.add_argument("--model", type=str, choices=["all", "qwen/qwen3.8-27b", "gemini-3.5-flash-lite"], default="all")
    parser.add_argument("--force", action="store_true", help="Force re-evaluation of models")
    args = parser.parse_args()

    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings)

    pinned_model = "qwen/qwen3.8-27b"
    fallback_model = "gemini-3.5-flash-lite"

    cache_file = os.path.join(project_root, "data", "calibration_results.json")
    cached_data = {}
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached_data = json.load(f)
        except Exception:
            cached_data = {}

    print("================================================================================")
    print("PROMPT 8E TASK 4: SEPARATE MODEL CALIBRATION & CONSISTENCY BENCHMARK")
    print(f"Target Selection: {args.model}")
    print("================================================================================")

    pinned_res = cached_data.get(pinned_model)
    fallback_res = cached_data.get(fallback_model)

    if args.model in ("all", pinned_model) and (args.force or not pinned_res):
        pinned_res = run_model_calibration(evaluator, pinned_model, pace_s=0.6)
        print_distribution_summary(pinned_res)
        cached_data[pinned_model] = pinned_res
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cached_data, f, indent=2)
    elif pinned_res:
        print_distribution_summary(pinned_res)

    if args.model in ("all", fallback_model) and (args.force or not fallback_res):
        fallback_res = run_model_calibration(evaluator, fallback_model, pace_s=0.6)
        print_distribution_summary(fallback_res)
        cached_data[fallback_model] = fallback_res
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cached_data, f, indent=2)
    elif fallback_res:
        print_distribution_summary(fallback_res)

    if pinned_res and fallback_res:
        # 3. Model Comparison & Consistency
        print("\n" + "=" * 80)
        print("MODEL COMPARISON & CONSISTENCY ANALYSIS")
        print("=" * 80)
        mean_diff = pinned_res["mean"] - fallback_res["mean"]
        corr = pearson_correlation(pinned_res["item_means"], fallback_res["item_means"])

        print(f"Pinned Model Mean Score   : {pinned_res['mean']:.2f} / 100")
        print(f"Fallback Model Mean Score : {fallback_res['mean']:.2f} / 100")
        print(f"Mean Score Difference     : {mean_diff:+.2f} points")
        print(f"Pearson Correlation (r)   : {corr:.3f} across 20 mixed interview items")

        # 4. Save separate thresholds to config.yaml
        update_config_thresholds(pinned_res, fallback_res)
    print("\nCalibration successfully completed!")

if __name__ == "__main__":
    main()
