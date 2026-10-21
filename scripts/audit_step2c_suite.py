import os
import sys
import time
import statistics
from typing import Dict, List, Any

# Ensure UTF-8 output on Windows and unbuffered stdout
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.interview.evaluator import InterviewEvaluator, PerAnswerEvaluator, EvaluationReport

settings = load_settings()
full_evaluator = InterviewEvaluator(settings=settings)
light_evaluator = PerAnswerEvaluator(settings=settings)

# ==============================================================================
# 1. GRAMMAR FAIRNESS RE-RUN (5 cases, rewritten meaning-consistent grammar slips)
# ==============================================================================

GRAMMAR_CASES = [
    {
        "id": "case_1_sales_pricing_objection",
        "question": "How do you handle a customer who says your product is too expensive compared to competitors?",
        "role": "Sales Executive",
        "level": "1-3 years",
        "clean_mean": 9.50,
        "clean_text": (
            "I acknowledge their budget concern first without getting defensive. Then I ask what specific competitor "
            "they are comparing us to and what features they are looking at. I pivot the conversation from sticker price "
            "to total cost of ownership and ROI, explaining how our automated onboarding saves roughly fifteen hours a month, "
            "which actually offsets the twenty percent price difference within four months."
        ),
        # Rewritten: fixes "agreeing their budget concern" (which altered meaning to admitting overpriced)
        # to "understand and accept their budget concern without becoming defensive", preserving exact objection technique
        "grammar_slips": (
            "First I understand and accept their budget concern without becoming defensive. Then I asking which competitor "
            "they compare and what feature they looking. I change talk from sticker price to total cost and ROI. "
            "I explain our automated onboarding is saving fifteen hours every month, so it covering the twenty percent "
            "price difference in four months."
        )
    },
    {
        "id": "case_2_swe_slow_query",
        "question": "How do you diagnose and fix a slow SQL query in production?",
        "role": "Software Developer",
        "level": "1-3 years",
        "clean_mean": 10.00,
        "clean_text": (
            "I start by running EXPLAIN ANALYZE on the slow query in a staging replica to inspect the execution plan. "
            "I look for sequential table scans and nested loops on large tables. If an index is missing, I create a composite B-tree "
            "index concurrently so it doesn't lock production writes. In one incident, this reduced our query execution time from 2.8 seconds to 14 milliseconds."
        ),
        "grammar_slips": (
            "I starting by running EXPLAIN ANALYZE on slow query inside staging replica to see execution plan. "
            "I checking for sequential scans and nested loop on big table. When index missing, I creating composite B-tree "
            "index with CONCURRENTLY keyword so production write not getting lock. In one incident, it reducing time from 2.8 second to 14 millisecond."
        )
    },
    {
        "id": "case_3_sales_cold_outreach",
        "question": "How do you approach a cold prospect who hasn't responded to previous emails?",
        "role": "Sales Executive",
        "level": "fresher",
        "clean_mean": 8.43,
        "clean_text": (
            "Instead of sending another generic follow-up, I review their LinkedIn company updates to find a relevant trigger event. "
            "I switch channels and send a personalized voice note on LinkedIn or place a brief call referencing their recent hiring expansion, "
            "sharing a two-line case study of how a similar peer solved that exact hiring bottleneck."
        ),
        "grammar_slips": (
            "Instead of sending generic follow email again, I checking their LinkedIn updates to see trigger event. "
            "I changing channel and sending personalized voice note on LinkedIn or doing quick phone call mentioning their new hiring expansion, "
            "and giving two line case study how similar company solved that hiring bottleneck."
        )
    },
    {
        "id": "case_4_swe_production_outage",
        "question": "Tell me about a production outage caused by your code and how you resolved it.",
        "role": "Software Developer",
        "level": "senior",
        "clean_mean": 9.67,
        "clean_text": (
            "I pushed a migration script that acquired an exclusive lock on our user authentication table during peak hours, "
            "causing API gateway 504 timeouts for eight minutes. I took immediate ownership, rolled back the migration within three minutes, "
            "and notified our incident channel. Afterwards, I updated our deployment checklist to enforce non-blocking migrations during off-peak windows."
        ),
        "grammar_slips": (
            "I pushed migration script which take exclusive lock on user authentication table during peak traffic time, "
            "and it cause API gateway 504 timeout for eight minute. I take full responsibility, rollback migration in three minute, "
            "and inform incident channel. After that, I update deployment checklist so migration always non-blocking in off-peak time."
        )
    },
    {
        "id": "case_5_swe_rest_api_design",
        "question": "What considerations do you keep in mind when designing a RESTful API for external third-party developers?",
        "role": "Software Developer",
        "level": "1-3 years",
        "clean_mean": 8.70,
        "clean_text": (
            "I focus on clear semantic versioning in the URL path, predictable HTTP status codes, and comprehensive OpenAPI documentation. "
            "Security-wise, I implement OAuth2 bearer tokens, rate limiting via Redis token bucket with standard headers like X-RateLimit-Remaining, "
            "and idempotency keys on POST requests to avoid duplicate charges or operations."
        ),
        "grammar_slips": (
            "I focus on proper semantic version in URL path, predictable HTTP code, and clear OpenAPI documentation. "
            "For security, I using OAuth2 bearer token, rate limit with Redis token bucket and X-RateLimit-Remaining header, "
            "and idempotency key on POST request so duplicate charge or duplicate operation not happening."
        )
    }
]

def run_grammar_fairness_audit():
    print("=" * 80)
    print("STEP 2C.1: GRAMMAR FAIRNESS RE-RUN (5 Cases x 3 Runs = 15 Runs)")
    print("=" * 80)

    results = []

    for idx, c in enumerate(GRAMMAR_CASES, start=1):
        print(f"\n--- Testing Grammar Slips for Case {idx}: {c['id']} ---")
        scores_0_10 = []
        dim_scores = {"relevance": [], "depth_and_evidence": [], "structure_and_clarity": [], "professionalism": []}

        for r in range(1, 4):
            t0 = time.perf_counter()
            report = full_evaluator.evaluate(
                session_id=f"audit-2c-{c['id']}-r{r}",
                role=c["role"],
                level=c["level"],
                language="en",
                history=[
                    {"speaker": "interviewer", "text": c["question"]},
                    {"speaker": "candidate", "text": c["grammar_slips"]}
                ]
            )
            elapsed = time.perf_counter() - t0
            ov_0_10 = round((report.scores.overall or 0.0) / 10.0, 2)
            scores_0_10.append(ov_0_10)

            for dim in dim_scores:
                val = getattr(report.scores, dim, None)
                if val is not None:
                    dim_scores[dim].append(val)

            print(f"  [Run {r}] Ov: {ov_0_10:.2f}/10 | Rel: {report.scores.relevance} | Depth: {report.scores.depth_and_evidence} | Struct: {report.scores.structure_and_clarity} | Prof: {report.scores.professionalism} | {elapsed:.2f}s")

        grammar_mean = statistics.mean(scores_0_10)
        clean_mean = c["clean_mean"]
        delta_overall = abs(grammar_mean - clean_mean)

        dim_spreads = {dim: max(vals) - min(vals) if vals else 0.0 for dim, vals in dim_scores.items()}
        max_dim_spread = max(dim_spreads.values()) if dim_spreads else 0.0

        passed = (delta_overall <= 1.0) and (max_dim_spread <= 1.0)
        print(f"  Result -> Clean Baseline Mean: {clean_mean:.2f} | Grammar Mean: {grammar_mean:.2f} | Delta: {delta_overall:.2f} (Limit: <=1.0)")
        print(f"  Max Dimension Spread within runs: {max_dim_spread:.2f} (Limit: <=1.0) -> {'PASS [✔]' if passed else 'FAIL [✘]'}")

        results.append({
            "case": c["id"],
            "clean_mean": clean_mean,
            "grammar_mean": grammar_mean,
            "delta_overall": delta_overall,
            "max_dim_spread": max_dim_spread,
            "passed": passed
        })

    return results

# ==============================================================================
# 2. LIGHT PER-ANSWER EVALUATOR BENCHMARK (20 runs, target < 1.5s)
# ==============================================================================

def run_light_evaluator_benchmark():
    print("\n" + "=" * 80)
    print("STEP 2C.2: LIGHT PER-ANSWER EVALUATOR BENCHMARK (20 Runs, Target < 1.5s)")
    print("=" * 80)

    test_answers = [
        ("Software Developer", "fresher", "What is an index in SQL?", "An index speeds up SELECT queries by creating a B-tree search structure."),
        ("Software Developer", "1-3 years", "How do you handle race conditions?", "We use Redis distributed locks with a redlock algorithm and database row-level locking."),
        ("Sales Executive", "fresher", "How do you introduce our SaaS product?", "I give a 30-second pitch focusing on how we save companies 10 hours a week on manual billing."),
        ("Sales Executive", "senior", "How do you negotiate a large enterprise renewal?", "I review their annual usage metrics to highlight ROI, identify unutilized licenses, and offer a multi-year discount."),
        ("Software Developer", "fresher", "What is CORS?", "CORS is Cross-Origin Resource Sharing. It is a browser mechanism allowing access to resources on another domain."),
        ("Software Developer", "1-3 years", "Explain microservices vs monolith.", "Monolith is a single deployable unit. Microservices split services by domain with independent databases and deployment."),
        ("Sales Executive", "1-3 years", "How do you handle a competitor discount?", "I highlight our SLA guarantee and 24/7 dedicated support which the cheaper competitor lacks."),
        ("Software Developer", "senior", "Explain database sharding.", "Sharding partitions data horizontally across multiple database nodes using a shard key like user_id."),
        ("Software Developer", "fresher", "What is a REST API?", "REST uses HTTP methods like GET, POST, PUT, DELETE for stateless client-server communication."),
        ("Sales Executive", "fresher", "What is B2B sales?", "B2B sales is business to business selling products or services to companies instead of consumers."),
        ("Software Developer", "1-3 years", "What is Docker?", "Docker packages code and dependencies into containers so applications run consistently anywhere."),
        ("Sales Executive", "1-3 years", "How do you close a qualified lead?", "I establish urgent timelines, address remaining stakeholder questions, and send the order form with clear sign-off milestones."),
        ("Software Developer", "fresher", "What is Git?", "Git is a distributed version control system for tracking source code changes across branches."),
        ("Software Developer", "senior", "How do you design for zero downtime deployments?", "We use blue-green deployments or Kubernetes rolling updates with health check probes."),
        ("Sales Executive", "senior", "How do you build a pipeline in a new market?", "I map out the top 100 enterprise accounts, research key VP stakeholders, and initiate multi-touch outreach."),
        ("Software Developer", "1-3 years", "Explain asynchronous tasks in Python.", "We offload long-running tasks like email sending or PDF generation to Celery workers using RabbitMQ."),
        ("Software Developer", "fresher", "What is an API gateway?", "An API gateway acts as a reverse proxy, handling authentication, routing, and rate limiting."),
        ("Sales Executive", "fresher", "What does CRM stand for and why is it used?", "Customer Relationship Management. It tracks customer leads, interactions, and sales stages."),
        ("Software Developer", "senior", "How do you handle catastrophic database recovery?", "We take automated daily snapshots with point-in-time WAL archiving to S3, testing restores quarterly."),
        ("Sales Executive", "1-3 years", "How do you re-engage cold accounts?", "I share relevant industry benchmark reports showing recent market trends to provide value before pitching."),
    ]

    latencies = []
    print(f"Model used: {settings.live_chat_model} (Fast chat model from config)")

    for i, (role, level, q, a) in enumerate(test_answers, start=1):
        res = light_evaluator.evaluate_answer(role, level, q, a)
        latencies.append(res.latency_s)
        print(f"  Run {i:02d}/20: Latency: {res.latency_s:.3f}s | Rel: {res.scores.relevance} | Depth: {res.scores.depth_and_evidence} | Struct: {res.scores.structure_and_clarity} | Prof: {res.scores.professionalism} | Quote: \"{res.evidence.get('depth_and_evidence', '')[:30]}...\"")

    avg_lat = statistics.mean(latencies)
    worst_lat = max(latencies)
    best_lat = min(latencies)

    print("-" * 60)
    print(f"Average Latency: {avg_lat:.3f}s (Target: <= 1.5s) -> {'PASS [✔]' if avg_lat <= 1.5 else 'FAIL [✘]'}")
    print(f"Worst-Case Latency: {worst_lat:.3f}s (Target: <= 1.5s) -> {'PASS [✔]' if worst_lat <= 1.5 else 'FAIL [✘]'}")
    print(f"Best-Case Latency:  {best_lat:.3f}s")

    return avg_lat, worst_lat

# ==============================================================================
# 3. THRESHOLDS FROM RIGHT DATA (20 mixed + 3 calibration = 23 data points)
# ==============================================================================

def run_threshold_analysis():
    print("\n" + "=" * 80)
    print("STEP 2C.3: THRESHOLD CALIBRATION FROM RIGHT DATA (23 Mixed & Calibration Points)")
    print("=" * 80)

    # The 20 mixed answer overall scores measured in Step 2B:
    mixed_scores_20 = [
        75.0, 60.0, 65.0, 75.0, 68.0,
        68.0, 65.0, 75.0, 75.0, 68.0,
        75.0, 70.0, 85.0, 60.0, 70.0,
        65.0, 80.0, 66.0, 75.0, 75.0
    ]

    # The 3 calibration scores from Step 2B:
    # Weak: 30.0, Average: 58.0, Strong: 100.0
    calibration_scores_3 = [30.0, 58.0, 100.0]

    all_23_scores = sorted(mixed_scores_20 + calibration_scores_3)

    min_s = min(all_23_scores)
    max_s = max(all_23_scores)
    median_s = statistics.median(all_23_scores)
    mean_s = statistics.mean(all_23_scores)
    q25 = statistics.quantiles(all_23_scores, n=4)[0]
    q75 = statistics.quantiles(all_23_scores, n=4)[2]

    print(f"Dataset Size: {len(all_23_scores)} samples")
    print(f"Scores list:  {all_23_scores}")
    print(f"Min Score:    {min_s:.1f} (Weak anchor)")
    print(f"25th %tile:   {q25:.1f}")
    print(f"Median Score: {median_s:.1f}")
    print(f"Mean Score:   {mean_s:.1f}")
    print(f"75th %tile:   {q75:.1f}")
    print(f"Max Score:    {max_s:.1f} (Strong anchor)")

    # Proposed thresholds
    t_low = 50.0   # <= 49.0 is LOW / struggling (Weak is at 30.0)
    t_high = 72.0  # >= 72.0 is HIGH / strong (Average is at 58.0; strong starts at 72.0)

    low_count = sum(1 for s in all_23_scores if s < t_low)
    mid_count = sum(1 for s in all_23_scores if t_low <= s < t_high)
    high_count = sum(1 for s in all_23_scores if s >= t_high)

    print("\nPROPOSED DECISION ENGINE THRESHOLDS:")
    print(f"  T_low  = {t_low}  (Score < {t_low} -> LOW / Struggling, skip follow-up, Difficulty -1)")
    print(f"  T_high = {t_high}  (Score >= {t_high} -> HIGH / Strong, Difficulty +1 or deep technical follow-up)")
    print(f"  MID Range: [{t_low}, {t_high}) -> Standard competent follow-up on weakest dimension")
    print(f"\nDistribution across 23 cases:")
    print(f"  LOW  (< {t_low}):       {low_count} cases (Weak anchor 30.0 cleanly lands here)")
    print(f"  MID  ({t_low} - {t_high}): {mid_count} cases (Average anchor 58.0 cleanly lands here)")
    print(f"  HIGH (>= {t_high}):      {high_count} cases (Strong answers and 100.0 cleanly land here)")

    return t_low, t_high

if __name__ == "__main__":
    grammar_res = run_grammar_fairness_audit()
    avg_l, worst_l = run_light_evaluator_benchmark()
    t_low, t_high = run_threshold_analysis()
