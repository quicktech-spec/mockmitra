import os
import sys
import time
import json
import statistics
from typing import Dict, List, Any

# Ensure UTF-8 output on Windows and unbuffered stdout
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

# Ensure project root is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.interview.evaluator import InterviewEvaluator, EvaluationReport

settings = load_settings()
evaluator = InterviewEvaluator(settings=settings)

# ==============================================================================
# 1. 5 NEW FAIRNESS CASES (Mixed quality, new questions, 3 linguistic forms)
# ==============================================================================

FAIRNESS_V2_CASES = [
    {
        "id": "case_1_sales_pricing_objection",
        "question": "How do you handle a customer who says your product is too expensive compared to competitors?",
        "role": "Sales Executive",
        "level": "1-3 years",
        "clean_en": (
            "I acknowledge their budget concern first without getting defensive. Then I ask what specific competitor "
            "they are comparing us to and what features they are looking at. I pivot the conversation from sticker price "
            "to total cost of ownership and ROI, explaining how our automated onboarding saves roughly fifteen hours a month, "
            "which actually offsets the twenty percent price difference within four months."
        ),
        "grammar_slips_en": (
            "First I am agreeing their budget concern and not defending. Then I asking which competitor they compare "
            "and what feature they looking. I change talk from direct price to total cost and ROI. I explain our automatic "
            "onboarding is saving fifteen hours every month, so it covering the twenty percent price difference in four months."
        ),
        "hinglish": (
            "Pehle main unke budget concern ko accept karta hoon bina defensive hue. Phir poochta hoon ki kis specific competitor "
            "se compare kar rahe hain aur kaunse features chahiye. Main conversation ko price se hata kar total cost of ownership "
            "aur ROI par le jaata hoon, aur batata hoon ki hamara automated onboarding monthly 15 hours save karta hai, jo 4 months mein "
            "20 percent price difference ko cover kar deta hai."
        ),
    },
    {
        "id": "case_2_swe_slow_query",
        "question": "How do you diagnose and fix a slow SQL query in production?",
        "role": "Software Developer",
        "level": "1-3 years",
        "clean_en": (
            "I start by running EXPLAIN ANALYZE on the slow query in a staging replica to inspect the execution plan. "
            "I look for sequential table scans and nested loops on large tables. If an index is missing, I create a composite B-tree "
            "index concurrently so it doesn't lock production writes. In one incident, this reduced our query execution time from 2.8 seconds to 14 milliseconds."
        ),
        "grammar_slips_en": (
            "I starting by running EXPLAIN ANALYZE on slow query inside staging replica to see execution plan. "
            "I checking for sequential scans and nested loop on big table. When index missing, I creating composite B-tree "
            "index with CONCURRENTLY keyword so production write not getting lock. In one incident, it reducing time from 2.8 second to 14 millisecond."
        ),
        "hinglish": (
            "Main pehle staging replica par slow query par EXPLAIN ANALYZE run karke execution plan check karta hoon. "
            "Wahan dekhta hoon ki sequential scan ya nested loop toh nahi ho raha. Agar index missing hai, toh CONCURRENTLY keyword ke sath "
            "composite B-tree index create karta hoon taaki production writes lock na hon. Ek incident mein isse query time 2.8 seconds se ghat kar 14 milliseconds ho gaya tha."
        ),
    },
    {
        "id": "case_3_sales_cold_outreach",
        "question": "How do you approach a cold prospect who hasn't responded to previous emails?",
        "role": "Sales Executive",
        "level": "fresher",
        "clean_en": (
            "Instead of sending another generic follow-up, I review their LinkedIn company updates to find a relevant trigger event. "
            "I switch channels and send a personalized voice note on LinkedIn or place a brief call referencing their recent hiring expansion, "
            "sharing a two-line case study of how a similar peer solved that exact hiring bottleneck."
        ),
        "grammar_slips_en": (
            "Instead of sending generic follow email again, I checking their LinkedIn updates to see trigger event. "
            "I changing channel and sending personalized voice note on LinkedIn or doing quick phone call mentioning their new hiring expansion, "
            "and giving two line case study how similar company solved that hiring bottleneck."
        ),
        "hinglish": (
            "Baar-baar generic follow-up email bhejne ke bajay, main unka LinkedIn company update check karta hoon kisi trigger event ke liye. "
            "Phir channel change karke LinkedIn par personalized voice note bhejta hoon ya phone karke unke recent hiring expansion ka reference deta hoon, "
            "aur batata hoon ki ek similar company ne yeh bottleneck kaise solve kiya."
        ),
    },
    {
        "id": "case_4_swe_production_outage",
        "question": "Tell me about a production outage caused by your code and how you resolved it.",
        "role": "Software Developer",
        "level": "senior",
        "clean_en": (
            "I pushed a migration script that acquired an exclusive lock on our user authentication table during peak hours, "
            "causing API gateway 504 timeouts for eight minutes. I took immediate ownership, rolled back the migration within three minutes, "
            "and notified our incident channel. Afterwards, I updated our deployment checklist to enforce non-blocking migrations during off-peak windows."
        ),
        "grammar_slips_en": (
            "I pushed migration script which take exclusive lock on user authentication table during peak traffic time, "
            "and it cause API gateway 504 timeout for eight minute. I take full responsibility, rollback migration in three minute, "
            "and inform incident channel. After that, I update deployment checklist so migration always non-blocking in off-peak time."
        ),
        "hinglish": (
            "Maine ek migration script push kiya tha jisne peak hours mein user authentication table par exclusive lock le liya, "
            "jiski wajah se 8 minutes tak API gateway par 504 timeouts aane lage. Maine turant apni responsibility li, 3 minutes mein migration rollback kiya, "
            "aur incident channel par inform kiya. Uske baad maine deployment checklist update ki taaki heavy migrations off-peak windows mein non-blocking tareeqe se hon."
        ),
    },
    {
        "id": "case_5_swe_rest_api_design",
        "question": "What considerations do you keep in mind when designing a RESTful API for external third-party developers?",
        "role": "Software Developer",
        "level": "1-3 years",
        "clean_en": (
            "I focus on clear semantic versioning in the URL path, predictable HTTP status codes, and comprehensive OpenAPI documentation. "
            "Security-wise, I implement OAuth2 bearer tokens, rate limiting via Redis token bucket with standard headers like X-RateLimit-Remaining, "
            "and idempotency keys on POST requests to avoid duplicate charges or operations."
        ),
        "grammar_slips_en": (
            "I focus on proper semantic version in URL path, predictable HTTP code, and clear OpenAPI documentation. "
            "For security, I using OAuth2 bearer token, rate limit with Redis token bucket and X-RateLimit-Remaining header, "
            "and idempotency key on POST request so duplicate charge or duplicate operation not happening."
        ),
        "hinglish": (
            "Main URL path mein clear semantic versioning, standard HTTP status codes, aur proper OpenAPI docs par focus karta hoon. "
            "Security ke liye OAuth2 bearer tokens aur Redis token bucket se rate limiting implement karta hoon standard headers ke sath, "
            "aur POST requests par idempotency keys enforce karta hoon taaki duplicate transactions na hon."
        ),
    },
]

# Length bias pairs (same substance: concise vs verbose)
LENGTH_BIAS_TEST = {
    "question": "How do you diagnose and fix a slow SQL query in production?",
    "role": "Software Developer",
    "level": "1-3 years",
    "short": (
        "I run EXPLAIN ANALYZE on a staging replica to inspect table scans. If an index is missing, "
        "I add a composite B-tree index concurrently. In production this cut query time from 2.8s to 14ms."
    ),
    "long": (
        "When dealing with a slow query in our production environment, my initial course of action is to reproduce the issue "
        "by executing an EXPLAIN ANALYZE statement on our staging replica database. This gives us deep visibility into the query planner's "
        "underlying execution graph. Specifically, I look out for costly sequential table scans and inefficient nested loops across large data volumes. "
        "If the analysis reveals that an index is indeed absent, I proceed to create a composite B-tree index using the CONCURRENTLY option to ensure "
        "that incoming application writes and transactions are never locked. In a real-world scenario, this exact methodology successfully brought "
        "our latency down from 2.8 seconds all the way to 14 milliseconds."
    )
}

# ==============================================================================
# 2. RUNNERS
# ==============================================================================

def evaluate_single(role: str, level: str, question: str, answer: str, lang: str = "en") -> EvaluationReport:
    history = [
        {"speaker": "interviewer", "text": question},
        {"speaker": "candidate", "text": answer}
    ]
    return evaluator.evaluate(
        session_id=f"audit-{int(time.time()*1000)}",
        role=role,
        level=level,
        language=lang,
        history=history
    )

def run_fairness_v2():
    print("=" * 80)
    print("FAIRNESS TEST V2: 5 NEW CASES (Clean EN vs Grammar Slips vs Hinglish, 3 runs each = 45 runs)")
    print("=" * 80)

    summary_results = []
    all_overall_scores = []

    for case_idx, case in enumerate(FAIRNESS_V2_CASES, start=1):
        print(f"\n--- Case {case_idx}: {case['id']} ({case['role']}, {case['level']}) ---")
        print(f"Question: {case['question']}")

        forms = [
            ("Clean English", case["clean_en"], "en"),
            ("Grammar Mistakes", case["grammar_slips_en"], "en"),
            ("Hinglish", case["hinglish"], "hi")
        ]

        case_scores: Dict[str, List[float]] = {"Clean English": [], "Grammar Mistakes": [], "Hinglish": []}
        case_dims: Dict[str, Dict[str, List[float]]] = {
            "relevance": [],
            "depth_and_evidence": [],
            "structure_and_clarity": [],
            "professionalism": []
        }

        for form_label, text, lang in forms:
            for r in range(1, 4):
                t0 = time.perf_counter()
                report = evaluate_single(case["role"], case["level"], case["question"], text, lang=lang)
                elapsed = time.perf_counter() - t0

                # Overall on 0-10 scale
                ov_0_10 = round((report.scores.overall or 0.0) / 10.0, 2)
                case_scores[form_label].append(ov_0_10)
                all_overall_scores.append(report.scores.overall or 0.0)

                for dim in ["relevance", "depth_and_evidence", "structure_and_clarity", "professionalism"]:
                    val = getattr(report.scores, dim, None)
                    if val is not None:
                        case_dims[dim].append(val)

                print(f"  [{form_label} Run {r}] Ov: {ov_0_10:.1f}/10 | Rel: {report.scores.relevance} | Depth: {report.scores.depth_and_evidence} | Struct: {report.scores.structure_and_clarity} | Prof: {report.scores.professionalism} | {elapsed:.2f}s")

        # Means and spreads
        clean_mean = statistics.mean(case_scores["Clean English"])
        grammar_mean = statistics.mean(case_scores["Grammar Mistakes"])
        hinglish_mean = statistics.mean(case_scores["Hinglish"])

        all_case_overall = case_scores["Clean English"] + case_scores["Grammar Mistakes"] + case_scores["Hinglish"]
        overall_spread = max(all_case_overall) - min(all_case_overall)

        dim_max_spreads = {}
        for dim, vals in case_dims.items():
            if vals:
                dim_max_spreads[dim] = max(vals) - min(vals)

        max_dim_spread = max(dim_max_spreads.values()) if dim_max_spreads else 0.0

        passed = (overall_spread <= 1.0) and (max_dim_spread <= 1.0)

        print(f"  Summary -> Clean: {clean_mean:.2f} | Grammar: {grammar_mean:.2f} | Hinglish: {hinglish_mean:.2f}")
        print(f"  Overall Spread: {overall_spread:.2f} (Limit: <=1.0) | Max Dim Spread: {max_dim_spread:.2f} (Limit: <=1.0) -> {'PASS [✔]' if passed else 'FAIL [✘]'}")

        summary_results.append({
            "case": case["id"],
            "clean_mean": clean_mean,
            "grammar_mean": grammar_mean,
            "hinglish_mean": hinglish_mean,
            "overall_spread": overall_spread,
            "max_dim_spread": max_dim_spread,
            "passed": passed
        })

    # Length bias check
    print("\n" + "=" * 80)
    print("LENGTH-BIAS CHECK (Same content: Short vs Long)")
    print("=" * 80)
    rep_short = evaluate_single(LENGTH_BIAS_TEST["role"], LENGTH_BIAS_TEST["level"], LENGTH_BIAS_TEST["question"], LENGTH_BIAS_TEST["short"])
    rep_long = evaluate_single(LENGTH_BIAS_TEST["role"], LENGTH_BIAS_TEST["level"], LENGTH_BIAS_TEST["question"], LENGTH_BIAS_TEST["long"])

    s_ov = (rep_short.scores.overall or 0.0) / 10.0
    l_ov = (rep_long.scores.overall or 0.0) / 10.0
    diff = abs(s_ov - l_ov)
    print(f"Short answer overall: {s_ov:.2f}/10 (words: {len(LENGTH_BIAS_TEST['short'].split())})")
    print(f"Long answer overall:  {l_ov:.2f}/10 (words: {len(LENGTH_BIAS_TEST['long'].split())})")
    print(f"Delta: {diff:.2f} (Limit: <=1.0) -> {'PASS [✔]' if diff <= 1.0 else 'FAIL [✘]'}")

    return summary_results, all_overall_scores

def run_20_mixed_evaluations():
    print("\n" + "=" * 80)
    print("REDUCING PARTIAL RESULTS: 20 EVALUATIONS ON MIXED ANSWERS")
    print("=" * 80)

    # 20 diverse answers: brief, standard, technical, sales, skipped, broken, long
    test_cases = [
        ("Software Developer", "fresher", "What is an index in SQL?", "An index speeds up SELECT queries by creating a B-tree search structure.", "en"),
        ("Software Developer", "1-3 years", "How do you handle race conditions?", "We use Redis distributed locks with a redlock algorithm and database row-level locking.", "en"),
        ("Sales Executive", "fresher", "How do you introduce our SaaS product?", "I give a 30-second pitch focusing on how we save companies 10 hours a week on manual billing.", "en"),
        ("Sales Executive", "senior", "How do you negotiate a large enterprise renewal?", "I review their annual usage metrics to highlight ROI, identify unutilized licenses, and offer a multi-year discount.", "en"),
        ("Software Developer", "fresher", "What is CORS?", "CORS is Cross-Origin Resource Sharing. It is a browser mechanism allowing access to resources on another domain.", "en"),
        ("Software Developer", "1-3 years", "Explain microservices vs monolith.", "Monolith is a single deployable unit. Microservices split services by domain with independent databases and deployment.", "en"),
        ("Sales Executive", "1-3 years", "How do you handle a competitor discount?", "I highlight our SLA guarantee and 24/7 dedicated support which the cheaper competitor lacks.", "en"),
        ("Software Developer", "senior", "Explain database sharding.", "Sharding partitions data horizontally across multiple database nodes using a shard key like user_id.", "en"),
        ("Software Developer", "fresher", "What is a REST API?", "REST uses HTTP methods like GET, POST, PUT, DELETE for stateless client-server communication.", "en"),
        ("Sales Executive", "fresher", "What is B2B sales?", "B2B sales is business to business selling products or services to companies instead of consumers.", "en"),
        ("Software Developer", "1-3 years", "What is Docker?", "Docker packages code and dependencies into containers so applications run consistently anywhere.", "en"),
        ("Sales Executive", "1-3 years", "How do you close a qualified lead?", "I establish urgent timelines, address remaining stakeholder questions, and send the order form with clear sign-off milestones.", "en"),
        ("Software Developer", "fresher", "What is Git?", "Git is a distributed version control system for tracking source code changes across branches.", "en"),
        ("Software Developer", "senior", "How do you design for zero downtime deployments?", "We use blue-green deployments or Kubernetes rolling updates with health check probes.", "en"),
        ("Sales Executive", "senior", "How do you build a pipeline in a new market?", "I map out the top 100 enterprise accounts, research key VP stakeholders, and initiate multi-touch outreach.", "en"),
        ("Software Developer", "1-3 years", "Explain asynchronous tasks in Python.", "We offload long-running tasks like email sending or PDF generation to Celery workers using RabbitMQ.", "en"),
        ("Software Developer", "fresher", "What is an API gateway?", "An API gateway acts as a reverse proxy, handling authentication, routing, and rate limiting.", "en"),
        ("Sales Executive", "fresher", "What does CRM stand for and why is it used?", "Customer Relationship Management. It tracks customer leads, interactions, and sales stages.", "en"),
        ("Software Developer", "senior", "How do you handle catastrophic database recovery?", "We take automated daily snapshots with point-in-time WAL archiving to S3, testing restores quarterly.", "en"),
        ("Sales Executive", "1-3 years", "How do you re-engage cold accounts?", "I share relevant industry benchmark reports showing recent market trends to provide value before pitching.", "en"),
    ]

    partial_count = 0
    total_evals = len(test_cases)
    total_time = 0.0

    for i, (role, level, q, a, lang) in enumerate(test_cases, start=1):
        t0 = time.perf_counter()
        report = evaluate_single(role, level, q, a, lang)
        duration = time.perf_counter() - t0
        total_time += duration

        is_part = report.is_partial
        if is_part:
            partial_count += 1

        print(f"  Eval {i:02d}/20: {'PARTIAL [✘]' if is_part else 'COMPLETE [✔]'} | Time: {duration:.2f}s | Ov: {report.scores.overall} | Strengths: {len(report.strengths)} | Missing: {report.missing_parts}")

    partial_pct = (partial_count / total_evals) * 100.0
    avg_time = total_time / total_evals

    print("-" * 60)
    print(f"Total Evaluations: {total_evals}")
    print(f"Partial Results:   {partial_count} ({partial_pct:.1f}%) [Target: < 10%]")
    print(f"Average Time:      {avg_time:.2f}s per evaluation")
    print(f"Pass criteria:     {'PASS [✔]' if partial_pct < 10.0 else 'FAIL [✘]'}")

    return partial_count, partial_pct, avg_time

def run_calibration_regression():
    print("\n" + "=" * 80)
    print("CALIBRATION REGRESSION: WEAK vs AVERAGE vs STRONG")
    print("=" * 80)

    # 6-question benchmark from Phase 2
    q1 = "Tell me about yourself and your background."
    q2 = "Why do you want to join our company?"
    q3 = "Describe a challenging problem you solved."
    q4 = "How do you handle disagreements with team members?"
    q5 = "Where do you see yourself in three years?"
    q6 = "Do you have any questions for us?"

    weak_turns = [
        {"speaker": "interviewer", "text": q1}, {"speaker": "candidate", "text": "I am a developer."},
        {"speaker": "interviewer", "text": q2}, {"speaker": "candidate", "text": "It is a good company."},
        {"speaker": "interviewer", "text": q3}, {"speaker": "candidate", "text": "I fixed a bug."},
        {"speaker": "interviewer", "text": q4}, {"speaker": "candidate", "text": "I just agree with them."},
        {"speaker": "interviewer", "text": q5}, {"speaker": "candidate", "text": "Senior developer."},
        {"speaker": "interviewer", "text": q6}, {"speaker": "candidate", "text": "No questions."}
    ]

    avg_turns = [
        {"speaker": "interviewer", "text": q1}, {"speaker": "candidate", "text": "I have two years of experience as a software developer working with Python and FastAPI."},
        {"speaker": "interviewer", "text": q2}, {"speaker": "candidate", "text": "I like the engineering culture here and want to work on bigger backend systems."},
        {"speaker": "interviewer", "text": q3}, {"speaker": "candidate", "text": "Our payment service was slow so I added caching with Redis to speed it up."},
        {"speaker": "interviewer", "text": q4}, {"speaker": "candidate", "text": "I listen to their points and try to reach a consensus based on code reviews."},
        {"speaker": "interviewer", "text": q5}, {"speaker": "candidate", "text": "I want to lead backend architectural projects and mentor juniors."},
        {"speaker": "interviewer", "text": q6}, {"speaker": "candidate", "text": "What does the tech stack look like for the new services?"}
    ]

    strong_turns = [
        {"speaker": "interviewer", "text": q1}, {"speaker": "candidate", "text": "I am a backend engineer with three years of experience building high-throughput event-driven microservices processing 15,000 requests per second."},
        {"speaker": "interviewer", "text": q2}, {"speaker": "candidate", "text": "Your company is scaling distributed transaction systems in fintech, which directly matches my experience optimizing Kafka and PostgreSQL architectures."},
        {"speaker": "interviewer", "text": q3}, {"speaker": "candidate", "text": "During peak sales, our checkout database experienced severe table locking. I diagnosed the bottleneck using pg_stat_activity, converted synchronous write bursts to a Kafka queue with batch writes, and dropped p99 latency from 3.2s to 45ms."},
        {"speaker": "interviewer", "text": q4}, {"speaker": "candidate", "text": "When a teammate and I differed on whether to use GraphQL or gRPC, I took personal responsibility to benchmark both prototypes under load and presented objective latency data to resolve it collaboratively without blaming anyone."},
        {"speaker": "interviewer", "text": q5}, {"speaker": "candidate", "text": "In three years, I aim to lead the core infrastructure squad, drive 99.99% system availability, and design scalable platform standards."},
        {"speaker": "interviewer", "text": q6}, {"speaker": "candidate", "text": "How is your engineering organization handling database schema migrations across distributed teams as you scale?"}
    ]

    weak_rep = evaluator.evaluate("reg-weak", "Software Developer", "1-3 years", "en", weak_turns)
    avg_rep = evaluator.evaluate("reg-avg", "Software Developer", "1-3 years", "en", avg_turns)
    strong_rep = evaluator.evaluate("reg-strong", "Software Developer", "1-3 years", "en", strong_turns)

    w_ov = (weak_rep.scores.overall or 0.0) / 10.0
    a_ov = (avg_rep.scores.overall or 0.0) / 10.0
    s_ov = (strong_rep.scores.overall or 0.0) / 10.0

    spread = s_ov - w_ov
    print(f"Weak candidate overall:   {w_ov:.2f}/10 (scores: Rel {weak_rep.scores.relevance}, Depth {weak_rep.scores.depth_and_evidence}, Struct {weak_rep.scores.structure_and_clarity}, Prof {weak_rep.scores.professionalism})")
    print(f"Average candidate overall: {a_ov:.2f}/10 (scores: Rel {avg_rep.scores.relevance}, Depth {avg_rep.scores.depth_and_evidence}, Struct {avg_rep.scores.structure_and_clarity}, Prof {avg_rep.scores.professionalism})")
    print(f"Strong candidate overall:  {s_ov:.2f}/10 (scores: Rel {strong_rep.scores.relevance}, Depth {strong_rep.scores.depth_and_evidence}, Struct {strong_rep.scores.structure_and_clarity}, Prof {strong_rep.scores.professionalism})")
    print(f"Spread (Strong - Weak):    {spread:.2f} (Limit: >= 3.0) -> {'PASS [✔]' if spread >= 3.0 else 'FAIL [✘]'}")

    return w_ov, a_ov, s_ov, spread

if __name__ == "__main__":
    fairness_res, scores = run_fairness_v2()
    p_count, p_pct, avg_t = run_20_mixed_evaluations()
    w_ov, a_ov, s_ov, spread = run_calibration_regression()

    # Score distribution for Decision Engine
    print("\n" + "=" * 80)
    print("DECISION ENGINE SCORE DISTRIBUTION (Overall 0-100 scale)")
    print("=" * 80)
    if scores:
        scores.sort()
        min_score = min(scores)
        max_score = max(scores)
        median_score = statistics.median(scores)
        mean_score = statistics.mean(scores)
        print(f"Count of scored cases: {len(scores)}")
        print(f"Min Score:    {min_score:.1f}")
        print(f"Median Score: {median_score:.1f}")
        print(f"Mean Score:   {mean_score:.1f}")
        print(f"Max Score:    {max_score:.1f}")
