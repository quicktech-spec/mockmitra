import os
import sys
import time
import asyncio

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import edge_tts
from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator
from backend.audio.stt import GroqSTTAdapter
from backend.audio.tts import EdgeTTSAdapter

VOICE_CANDIDATE_ANSWERS_SW_DEV = [
    # Warm-up
    "Hello! I am Amit. I have around two years of experience as a backend engineer working primarily with Python, FastAPI, and PostgreSQL building microservices.",
    # Q1: REST API design
    "For REST APIs, I follow clean architectural patterns with Pydantic for validation, standard HTTP status codes, and JWT authentication with Redis token blacklisting.",
    # Follow-up
    "For example, in our payment gateway integration, we used idempotency keys and rate limiting to prevent duplicate transaction charges under heavy loads.",
    # Q2: Database optimization
    "We had a slow query on our order history table taking nearly four seconds. I ran EXPLAIN ANALYZE, added a composite B-tree index on user_id and created_at, and cut query latency to under forty milliseconds.",
    # Q3: Production incident
    "During a major flash sale, our memory usage spiked due to unclosed database connections. I diagnosed the leak using memory profiler, tuned the connection pool size, and stabilized the service.",
    # Q4: Ambiguous requirements
    "When requirements are vague, I immediately schedule a brief sync with the product manager to align on user stories, define clear acceptance criteria, and build a quick prototype.",
    # Q5: Code reviews
    "During code reviews, I look for test coverage, SQL injection vulnerabilities, proper error handling, and adhere to SOLID principles to keep our codebase maintainable.",
    # Q6: Monolith vs Microservices
    "I believe microservices offer great team autonomy and scaling, but for small teams, a well-modularized monolith is often much simpler to monitor, debug, and deploy."
]

async def run_voice_interview():
    settings = load_settings()
    init_db()
    db = SessionLocal()

    session_record = InterviewSession(
        role="Software Developer",
        level="1-3 years",
        language="en",
        status="IN_PROGRESS"
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)
    session_id = session_record.id

    stt_adapter = GroqSTTAdapter(settings=settings)
    tts_adapter = EdgeTTSAdapter(settings=settings)
    evaluator = InterviewEvaluator(settings=settings)

    engine = InterviewEngine(
        session_id=session_id,
        role="Software Developer",
        level="1-3 years",
        language="en",
        total_main_questions=6,
        settings=settings,
        db_session=db
    )

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data", "voice_session_turns")
    os.makedirs(data_dir, exist_ok=True)

    print("\n" + "=" * 75)
    print("RUNNING FULL VOICE-MODE INTERVIEW (Role: Software Developer, Level: 1-3 years)")
    print("=" * 75)
    print(f"Session ID: {session_id}")

    # 1. Warm-up
    interviewer_text = engine.start_interview()
    print(f"\n[Interviewer Initial]: \"{interviewer_text}\"")

    turn_stats = []
    is_finished = False
    ans_idx = 0

    while not is_finished and ans_idx < len(VOICE_CANDIDATE_ANSWERS_SW_DEV):
        cand_text = VOICE_CANDIDATE_ANSWERS_SW_DEV[ans_idx]
        ans_idx += 1

        # Synthesize candidate voice audio
        cand_wav = os.path.join(data_dir, f"candidate_turn_{ans_idx}.wav")
        comm = edge_tts.Communicate(cand_text, "en-IN-PrabhatNeural")
        await comm.save(cand_wav)

        # STT with 3-part timing measurement
        stt_res = stt_adapter.transcribe(cand_wav, language="en", wait_time_s=4.0)
        print(f"\n--- Turn {ans_idx} ---")
        print(f"[Candidate Spoke]: \"{stt_res.transcript}\"")
        print(f"[STT 3-Part Timing]: Wait: {stt_res.wait_time_s:.2f}s | Encode: {stt_res.encode_time_s:.4f}s | Groq Whisper API: {stt_res.api_time_s:.2f}s (Total: {stt_res.latency_ms:.1f}ms)")

        # LLM Reasoning
        t0_llm = time.perf_counter()
        reply, is_finished = engine.process_candidate_turn(
            stt_res.transcript,
            timings={"stt_time": stt_res.latency_ms / 1000.0}
        )
        llm_time = time.perf_counter() - t0_llm

        # TTS Synthesis for Interviewer reply
        t0_tts = time.perf_counter()
        interviewer_mp3 = os.path.join(data_dir, f"interviewer_turn_{ans_idx}.mp3")
        await tts_adapter.synthesize(reply, voice=settings.tts_voice_en, output_path=interviewer_mp3)
        tts_time = time.perf_counter() - t0_tts

        total_turn_latency = (stt_res.latency_ms / 1000.0) + llm_time + tts_time
        print(f"[Interviewer Reply]: \"{reply}\"")
        print(f"[Turn Latency]: STT: {stt_res.latency_ms/1000:.2f}s | LLM: {llm_time:.2f}s | TTS: {tts_time:.2f}s | Total: {total_turn_latency:.2f}s")

        turn_stats.append({
            "turn": ans_idx,
            "stt": stt_res.latency_ms / 1000.0,
            "llm": llm_time,
            "tts": tts_time,
            "total": total_turn_latency
        })

    print("\n" + "=" * 75)
    print(f"VOICE INTERVIEW COMPLETED. GENERATING FINAL EVALUATION WITH {settings.evaluation_model}...")
    print("=" * 75)

    t0_eval = time.perf_counter()
    report = evaluator.evaluate(
        session_id=session_id,
        role="Software Developer",
        level="1-3 years",
        language="en",
        history=engine.history,
        db_session=db
    )
    eval_time = time.perf_counter() - t0_eval

    print("\n" + "=" * 75)
    print(f"VOICE INTERVIEW EVALUATION REPORT (Evaluated in {eval_time:.2f}s)")
    print("=" * 75)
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
    print("=" * 75)

    db.close()
    return session_id, turn_stats, report

if __name__ == "__main__":
    asyncio.run(run_voice_interview())
