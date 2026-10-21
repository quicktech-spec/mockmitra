"""
calibrate_light_evaluator_distribution.py

Collects scores from the currently configured light evaluator model on:
- 3 anchor answers (Weak, Average, Strong)
- 20 mixed candidate answers
3 runs each (Total: (3 + 20) * 3 = 69 runs).

Paces calls to respect free-tier limits, logs 429s separately,
prints full distribution metrics, and calculates empirical T_low and T_high thresholds.
"""

import os
import sys
import time
import statistics
from typing import List, Tuple

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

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

def main():
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings)
    configured_model = getattr(settings, "per_answer_model", settings.evaluation_model)

    print("=" * 80)
    print("LIGHT EVALUATOR THRESHOLD CALIBRATION HARNESS")
    print(f"Configured Model: {configured_model}")
    print(f"Dataset: 3 Anchors (Weak, Average, Strong) + 20 Mixed Answers x 3 Runs = 69 Evaluations")
    print(f"Unified Scale: 0 - 100")
    print("=" * 80)

    rate_limit_429_count = 0
    anchor_scores = {"Weak": [], "Average": [], "Strong": []}
    mixed_scores = []
    all_scores = []

    # 1. Evaluate 3 Anchors (3 runs each = 9 calls)
    print("\n--- Running 3 Anchor Sets (3 runs each) ---")
    for name, role, level, q, a, ideal in ANCHORS:
        print(f"\nAnchor: [{name}]")
        for r in range(1, 4):
            t0 = time.perf_counter()
            try:
                res = evaluator.evaluate_answer(role, level, q, a, ideal_points=ideal)
                score = float(res.scores.overall) if res.scores.overall is not None else 0.0
                anchor_scores[name].append(score)
                all_scores.append(score)
                print(f"  Run {r}: Score = {score:5.1f} | Latency = {res.latency_s:.2f}s | Rel={res.scores.relevance} Depth={res.scores.depth_and_evidence} Struct={res.scores.structure_and_clarity} Prof={res.scores.professionalism}")
            except Exception as e:
                err_str = str(e)
                if "429" in err_str:
                    rate_limit_429_count += 1
                    print(f"  Run {r}: Hit 429 rate limit. Handled.")
                else:
                    print(f"  Run {r}: Failed: {e}")
            time.sleep(0.4)

    # 2. Evaluate 20 Mixed Answers (3 runs each = 60 calls)
    print("\n--- Running 20 Mixed Answers (3 runs each) ---")
    for i, (role, level, q, a, ideal) in enumerate(MIXED_20, start=1):
        runs_for_item = []
        for r in range(1, 4):
            try:
                res = evaluator.evaluate_answer(role, level, q, a, ideal_points=ideal)
                score = float(res.scores.overall) if res.scores.overall is not None else 0.0
                runs_for_item.append(score)
                mixed_scores.append(score)
                all_scores.append(score)
            except Exception as e:
                err_str = str(e)
                if "429" in err_str:
                    rate_limit_429_count += 1
                else:
                    print(f"  Mixed {i} Run {r} Error: {e}")
            time.sleep(0.4)
        avg_item = statistics.mean(runs_for_item) if runs_for_item else 0.0
        print(f"  Item {i:02d}/20: Runs={[round(s, 1) for s in runs_for_item]} | Mean={avg_item:5.1f} | Role: {role[:10]} | Q: {q[:30]}...")

    # 3. Statistical Distribution
    print("\n" + "=" * 80)
    print("EMPIRICAL SCORE DISTRIBUTION (0 - 100 SCALE)")
    print("=" * 80)

    print(f"\nTotal Evaluated Samples: {len(all_scores)}")
    print(f"Total 429 Rate Limits Hit: {rate_limit_429_count} (Separated from failures per Rule 5)")

    weak_mean = statistics.mean(anchor_scores["Weak"]) if anchor_scores["Weak"] else 0.0
    weak_max = max(anchor_scores["Weak"]) if anchor_scores["Weak"] else 0.0
    
    avg_mean = statistics.mean(anchor_scores["Average"]) if anchor_scores["Average"] else 0.0
    avg_min = min(anchor_scores["Average"]) if anchor_scores["Average"] else 0.0
    avg_max = max(anchor_scores["Average"]) if anchor_scores["Average"] else 0.0

    strong_mean = statistics.mean(anchor_scores["Strong"]) if anchor_scores["Strong"] else 0.0
    strong_min = min(anchor_scores["Strong"]) if anchor_scores["Strong"] else 0.0

    all_sorted = sorted(all_scores)
    quantiles = statistics.quantiles(all_sorted, n=10) # deciles

    print("\nAnchor Group Stats:")
    print(f"  Weak Anchor:    Min={min(anchor_scores['Weak']):.1f}, Mean={weak_mean:.1f}, Max={weak_max:.1f}")
    print(f"  Average Anchor: Min={avg_min:.1f}, Mean={avg_mean:.1f}, Max={avg_max:.1f}")
    print(f"  Strong Anchor:  Min={strong_min:.1f}, Mean={strong_mean:.1f}, Max={max(anchor_scores['Strong']):.1f}")

    print("\nFull Population Distribution (N={}):".format(len(all_sorted)))
    print(f"  Min:          {all_sorted[0]:.1f}")
    print(f"  10th %tile:   {quantiles[0]:.1f}")
    print(f"  25th %tile:   {statistics.quantiles(all_sorted, n=4)[0]:.1f}")
    print(f"  Median (50%): {statistics.median(all_sorted):.1f}")
    print(f"  Mean:         {statistics.mean(all_sorted):.1f}")
    print(f"  75th %tile:   {statistics.quantiles(all_sorted, n=4)[2]:.1f}")
    print(f"  90th %tile:   {quantiles[8]:.1f}")
    print(f"  Max:          {all_sorted[-1]:.1f}")
    print(f"  StdDev:       {statistics.stdev(all_sorted):.2f}")

    # Histogram buckets
    buckets = {"0-40 (Very Weak)": 0, "41-55 (Weak/Struggling)": 0, "56-75 (Competent)": 0, "76-88 (Strong)": 0, "89-100 (Exemplary)": 0}
    for s in all_sorted:
        if s <= 40:
            buckets["0-40 (Very Weak)"] += 1
        elif s <= 55:
            buckets["41-55 (Weak/Struggling)"] += 1
        elif s <= 75:
            buckets["56-75 (Competent)"] += 1
        elif s <= 88:
            buckets["76-88 (Strong)"] += 1
        else:
            buckets["89-100 (Exemplary)"] += 1

    print("\nDistribution Histogram:")
    for b_name, count in buckets.items():
        bar = "#" * count
        print(f"  {b_name:24s} | {count:2d} ({count/len(all_sorted)*100:4.1f}%) {bar}")

    # 4. Derivation of T_low and T_high
    # T_low separates Struggling (< T_low) from Competent (>= T_low)
    # Rationale: Must be strictly above Weak anchor max, and below Average anchor min.
    # Midpoint between weak_max and avg_min:
    t_low_recommended = round((weak_max + avg_min) / 2.0, 1)

    # T_high separates Competent (< T_high) from Strong (>= T_high)
    # Rationale: Must be strictly above Average anchor max, and below Strong anchor min.
    # Midpoint between avg_max and strong_min:
    t_high_recommended = round((avg_max + strong_min) / 2.0, 1)

    print("\n" + "=" * 80)
    print("MATHEMATICAL THRESHOLD DERIVATION")
    print("=" * 80)
    print(f"1. T_low Derivation:")
    print(f"   Max Weak Anchor Score = {weak_max:.1f}")
    print(f"   Min Average Anchor Score = {avg_min:.1f}")
    print(f"   T_low = Midpoint({weak_max:.1f}, {avg_min:.1f}) = {t_low_recommended:.1f}")
    print(f"   -> Any answer < {t_low_recommended} is classified LOW (Difficulty -1)")

    print(f"\n2. T_high Derivation:")
    print(f"   Max Average Anchor Score = {avg_max:.1f}")
    print(f"   Min Strong Anchor Score = {strong_min:.1f}")
    print(f"   T_high = Midpoint({avg_max:.1f}, {strong_min:.1f}) = {t_high_recommended:.1f}")
    print(f"   -> Any answer >= {t_high_recommended} is classified HIGH (Difficulty +1)")

    print(f"\nSummary Recommendation for config.yaml:")
    print(f"  t_low: {t_low_recommended}")
    print(f"  t_high: {t_high_recommended}")
    print("=" * 80)

if __name__ == "__main__":
    main()
