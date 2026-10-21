import os
import sys
import time
from datetime import datetime, timezone

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession, InterviewTurn
from backend.interview.evaluator import InterviewEvaluator

# The 6 standard questions for Software Developer (1-3 years)
QUESTIONS = [
    ("warm_up", "Hello and welcome! Please give me a brief overview of your professional software engineering experience, tech stack, and primary responsibilities."),
    ("q1", "How do you design scalable REST APIs, and what best practices do you follow for versioning, error handling, and security?"),
    ("q2", "Describe a time you noticed a severe database performance issue or slow query. What tools and indexing strategies did you use to optimize it?"),
    ("q3", "Tell me about a time you handled a critical production incident or memory leak. What was your diagnosis and post-mortem process?"),
    ("q4", "How do you handle ambiguous or rapidly changing requirements from product stakeholders during an active sprint?"),
    ("q5", "Walk me through how you conduct code reviews and what specific code quality or architectural patterns you look for?"),
    ("q6", "Can you discuss the architectural tradeoffs between microservices and a well-structured modular monolith in your experience?")
]

WEAK_ANSWERS = [
    "I code python.",
    "Use fast api.",
    "Restarted database.",
    "Fixed it.",
    "Talk to manager.",
    "Read the code.",
    "Microservices good."
]

AVERAGE_ANSWERS = [
    "I have about two years of experience doing backend development with Python and relational databases. I work on bug fixes and building new endpoints.",
    "I follow REST principles by using standard HTTP verbs like GET and POST. For errors, I return proper status codes like 400 or 500, and we use JWT tokens for auth.",
    "We had a slow query in our app so I looked at the database query log. I found missing indexes on the foreign key column and added an index which made it faster.",
    "Our server had high memory usage in production once. I checked the logs, found an unhandled loop, deployed a hotfix, and restarted the application.",
    "If requirements change, I discuss it with our product manager and team lead during standup to see what can be deprioritized from the sprint.",
    "In code reviews, I check for proper formatting, naming conventions, whether unit tests were added, and if the logic makes sense.",
    "Monoliths are easier to start with because everything is in one repository. Microservices are better when the team grows and different teams need to deploy independently."
]

STRONG_ANSWERS = [
    "I am a backend engineer with 2.5 years of experience building high-throughput microservices using Python, FastAPI, PostgreSQL, and Redis, serving over 500,000 daily active users.",
    "For scalable REST APIs, I enforce API versioning via URL paths (/v1), design idempotent endpoints using idempotency keys for POST requests, enforce request validation with Pydantic, and secure APIs using OAuth2/JWT with short-lived access tokens and token revocation in Redis.",
    "Our analytics query on a 15-million row orders table was timing out at 4.2 seconds. I analyzed the execution plan using EXPLAIN ANALYZE, identified a sequential scan, and created a composite B-tree index on (user_id, status, created_at). This reduced query latency from 4200ms to 28ms—a 99% improvement.",
    "During a Black Friday spike, our worker nodes threw OutOfMemory errors. I captured memory dumps using tracemalloc, discovered an unclosed SQLAlchemy session pool leaking database connections under load, increased the pool limits, introduced connection recycling, and documented the root cause in an incident post-mortem with preventative monitoring alerts.",
    "When product stakeholders introduce ambiguous scope mid-sprint, I schedule an immediate 15-minute alignment sync. I map out user acceptance criteria, evaluate engineering story point impact, and propose phased delivery—shipping the core MVP in the current sprint while backlogging edge cases for the next sprint.",
    "My code review checklist focuses on architectural consistency, adherence to SOLID principles, concurrency safety, and query N+1 detection. I verify test coverage exceeding 85%, ensure input sanitization against SQL injection and XSS, and provide constructive suggestions paired with reference links.",
    "In my experience, a modular monolith minimizes operational overhead, simplifies distributed transactions, and avoids network latency for small to mid-sized teams. We migrated to microservices only when domain boundaries and deployment cadences diverged across 4 distinct engineering squads, accepting the added complexity of distributed tracing and API gateways."
]

def run_calibration():
    settings = load_settings()
    init_db()
    db = SessionLocal()
    evaluator = InterviewEvaluator(settings=settings)

    test_runs = [
        ("weak", "Weak (one-word, vague)", WEAK_ANSWERS),
        ("average", "Average (generic, no metrics)", AVERAGE_ANSWERS),
        ("strong", "Strong (STAR with metrics)", STRONG_ANSWERS),
    ]

    results = {}

    for key, label, answers in test_runs:
        print("\n" + "=" * 70)
        print(f"RUNNING CALIBRATION EVALUATION: {label}")
        print("=" * 70)

        session_record = InterviewSession(
            role="Software Developer",
            level="1-3 years",
            language="en",
            status="COMPLETED (TEST DATA)",
            start_time=datetime.now(timezone.utc),
            end_time=datetime.now(timezone.utc)
        )
        db.add(session_record)
        db.commit()
        db.refresh(session_record)
        session_id = session_record.id

        history = []
        turn_order = 1
        for (q_key, q_text), ans in zip(QUESTIONS, answers):
            history.append({"speaker": "interviewer", "text": q_text, "state": q_key})
            db.add(InterviewTurn(
                session_id=session_id,
                turn_order=turn_order,
                speaker="interviewer",
                text=q_text,
                state=q_key
            ))
            turn_order += 1

            history.append({"speaker": "candidate", "text": ans, "state": q_key})
            db.add(InterviewTurn(
                session_id=session_id,
                turn_order=turn_order,
                speaker="candidate",
                text=ans,
                state=q_key
            ))
            turn_order += 1

        db.commit()

        t0 = time.perf_counter()
        report = evaluator.evaluate(
            session_id=session_id,
            role="Software Developer",
            level="1-3 years",
            language="en",
            history=history,
            db_session=db
        )
        elapsed = time.perf_counter() - t0

        results[key] = {
            "label": label,
            "session_id": session_id,
            "report": report,
            "time": elapsed
        }

        print(f"Evaluation completed in {elapsed:.2f}s")
        print(f"  Overall Score:             {report.scores.overall}/10")
        print(f"  Communication Clarity:     {report.scores.communication_clarity}/10")
        print(f"  Language Fluency:          {report.scores.language_fluency}/10")
        print(f"  Content & Examples:        {report.scores.content_and_examples}/10")
        print(f"  Confidence & Structure:    {report.scores.confidence_and_structure}/10")
        print(f"  Relevance:                 {report.scores.relevance}/10")
        print(f"  Weakest Question:          {report.weakest_question}")
        print(f"  Candidate Quote:           {report.candidate_original_answer}")

    db.close()

    print("\n" + "=" * 70)
    print("CALIBRATION SCORE SUMMARY TABLE")
    print("=" * 70)
    print(f"{'Dimension':<26} | {'Weak':<6} | {'Average':<8} | {'Strong':<7} | {'Gap (Strong-Weak)':<17}")
    print("-" * 75)

    dims = [
        ("Overall Score", "overall"),
        ("Communication Clarity", "communication_clarity"),
        ("Language Fluency", "language_fluency"),
        ("Content & Examples", "content_and_examples"),
        ("Confidence & Structure", "confidence_and_structure"),
        ("Relevance", "relevance"),
    ]

    for name, attr in dims:
        w_val = getattr(results["weak"]["report"].scores, attr)
        a_val = getattr(results["average"]["report"].scores, attr)
        s_val = getattr(results["strong"]["report"].scores, attr)
        gap = s_val - w_val
        print(f"{name:<26} | {w_val:<6.1f} | {a_val:<8.1f} | {s_val:<7.1f} | {gap:<+17.1f}")

    overall_gap = results["strong"]["report"].scores.overall - results["weak"]["report"].scores.overall
    print("-" * 75)
    print(f"Overall Gap: {overall_gap:.1f} points (Requirement: at least 3.0 points)")
    if overall_gap >= 3.0:
        print("[PASS] Evaluator is properly calibrated (separation >= 3 points).")
    else:
        print("[FAIL] Evaluator separation is less than 3 points. Prompt tuning needed.")

    return results

if __name__ == "__main__":
    run_calibration()
