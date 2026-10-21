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
from backend.db.models import InterviewSession
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator

CANDIDATE_ANSWERS_SALES_FRESHER = [
    # Warm-up answer
    "Hi, I am Rohan. I recently graduated in Business Administration. During college, I organized sponsorship drives for our annual fest and loved the thrill of convincing brands, which made me pursue sales.",
    # Q1: Pitching to cold client
    "I would first research the client's business to identify their specific challenges. Then, in the pitch, I would focus on how our solution saves them time or money rather than listing generic product features.",
    # Follow-up on Q1 if asked
    "For example, when pitching to local businesses for festival sponsorships, I showed them exact footfall numbers from last year so they could see the tangible return on investment.",
    # Q2: Rejection
    "When a prospect says no immediately, I don't get defensive. I politely ask if the timing is bad, or what their primary constraint is, so I can keep the door open for future follow-up.",
    # Q3: Persuasion
    "In college, my team wanted to spend our entire marketing budget on print flyers. I persuaded them with data to allocate seventy percent to targeted social media ads, resulting in double the registrations.",
    # Q4: Prioritizing leads
    "I categorize leads using the BANT framework. High-intent leads with urgent requirements and budget get contacted first thing in the morning, while colder leads get automated email sequences.",
    # Q5: Challenging target
    "Our college team had a target of raising two lakh rupees in sponsorships in three weeks. We set daily outreach metrics and divided targets into milestones, successfully reaching two point two lakhs.",
    # Q6: Missing product feature
    "I would be transparent and acknowledge that we don't have that feature today. Then I would ask what outcome they hope to achieve with it, and show how our current capabilities might satisfy their core need."
]

def run_text_interview():
    settings = load_settings()
    init_db()
    db = SessionLocal()

    session_record = InterviewSession(
        role="Sales Executive",
        level="fresher",
        language="en",
        status="IN_PROGRESS"
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)
    session_id = session_record.id

    engine = InterviewEngine(
        session_id=session_id,
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=6,
        settings=settings,
        db_session=db
    )

    evaluator = InterviewEvaluator(settings=settings)

    print("\n" + "=" * 70)
    print("RUNNING FULL TEXT-MODE INTERVIEW (Role: Sales Executive, Level: Fresher)")
    print("=" * 70)

    # 1. Start Interview
    interviewer_q = engine.start_interview()
    print(f"\n[Interviewer]: {interviewer_q}")

    answer_idx = 0
    is_finished = False

    while not is_finished and answer_idx < len(CANDIDATE_ANSWERS_SALES_FRESHER):
        cand_text = CANDIDATE_ANSWERS_SALES_FRESHER[answer_idx]
        answer_idx += 1
        print(f"\n[Candidate]: {cand_text}")

        t0_llm = time.perf_counter()
        reply, is_finished = engine.process_candidate_turn(cand_text, timings={"llm_time": 0.5})
        llm_time = time.perf_counter() - t0_llm
        print(f"\n[Interviewer]: {reply} (latency: {llm_time:.2f}s)")

    print("\n" + "=" * 70)
    print(f"INTERVIEW COMPLETE. GENERATING EVALUATION WITH {settings.evaluation_model}...")
    print("=" * 70)

    t0_eval = time.perf_counter()
    report = evaluator.evaluate(
        session_id=session_id,
        role="Sales Executive",
        level="fresher",
        language="en",
        history=engine.history,
        db_session=db
    )
    eval_time = time.perf_counter() - t0_eval

    print("\n" + "=" * 70)
    print(f"EVALUATION REPORT (Generated in {eval_time:.2f}s)")
    print("=" * 70)
    print(f"Overall Score:            {report.scores.overall}/10")
    print(f"Communication Clarity:    {report.scores.communication_clarity}/10")
    print(f"Language Fluency:         {report.scores.language_fluency}/10")
    print(f"Content & Examples:       {report.scores.content_and_examples}/10")
    print(f"Confidence & Structure:   {report.scores.confidence_and_structure}/10")
    print(f"Relevance:                {report.scores.relevance}/10")

    print("\nStrengths:")
    for i, s in enumerate(report.strengths, start=1):
        print(f" {i}. {s}")

    print("\nAreas for Improvement:")
    for i, imp in enumerate(report.improvements, start=1):
        print(f" {i}. {imp}")

    print(f"\nWeakest Question:         \"{report.weakest_question}\"")
    print(f"Candidate Original:       \"{report.candidate_original_answer}\"")
    print(f"\nRewritten STAR Response:\n\"{report.rewritten_better_answer}\"")
    print("=" * 70)

    db.close()
    return session_id, report, eval_time

if __name__ == "__main__":
    run_text_interview()
