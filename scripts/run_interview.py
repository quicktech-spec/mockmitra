import os
import sys
import time
import asyncio
import argparse
from datetime import datetime, timezone

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

import sounddevice as sd
import soundfile as sf
from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator
from backend.audio.stt import GroqSTTAdapter
from backend.audio.tts import EdgeTTSAdapter

async def run_cli_interview(args):
    settings = load_settings()
    init_db()
    db = SessionLocal()

    # 1. Create DB Session
    session_record = InterviewSession(
        role=args.role,
        level=args.level,
        language=args.lang,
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
        role=args.role,
        level=args.level,
        language=args.lang,
        total_main_questions=args.questions,
        settings=settings,
        db_session=db
    )

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)

    voice = settings.tts_voice_hi if args.lang == "hi" else settings.tts_voice_en

    print("\n" + "=" * 70)
    print("AI VOICE MOCK INTERVIEWER - LIVE SESSION")
    print("=" * 70)
    print(f"Session ID:   {session_id}")
    print(f"Target Role:  {args.role}")
    print(f"Level:        {args.level}")
    print(f"Language:     {'Hinglish' if args.lang == 'hi' else 'English (Indian accent)'}")
    print(f"Questions:    {args.questions} main questions")
    print(f"Mode:         {'Text Mode (Fast / Non-voice)' if args.text else 'Voice Mode (Microphone + TTS)'}")
    print("=" * 70 + "\n")

    # Start Interview
    interviewer_text = engine.start_interview()
    print(f"\n[Interviewer]: {interviewer_text}")

    if not args.text:
        audio_out = os.path.join(data_dir, "turn_intro.mp3")
        await tts_adapter.synthesize(interviewer_text, voice=voice, output_path=audio_out)
        try:
            os.startfile(audio_out)
        except Exception:
            pass

    is_finished = False

    while not is_finished:
        timings = {}

        if args.text:
            print("\n" + "-" * 50)
            candidate_text = input("[Candidate Answer (or 'skip'/'repeat')]: ").strip()
            if not candidate_text:
                candidate_text = "."
        else:
            print("\n" + "-" * 50)
            print("Prepare to speak your answer...")
            for c in range(2, 0, -1):
                print(f"Starting in {c}...")
                time.sleep(1)

            duration = 5
            samplerate = 16000
            print(f"[*** SPEAK NOW ({duration}s window) ***]")
            recording = sd.rec(int(duration * samplerate), samplerate=samplerate, channels=1, dtype='float32')
            sd.wait()
            print("[✔] Audio captured. Transcribing...")

            in_wav = os.path.join(data_dir, f"mic_turn_{engine.turn_order}.wav")
            sf.write(in_wav, recording.flatten(), samplerate)

            # STT with 3-part timing measurement
            stt_res = stt_adapter.transcribe(in_wav, language=args.lang, wait_time_s=duration)

            print(f"\n[STT Timing Breakdown]:")
            print(f"  1. Wait for speech end:  {stt_res.wait_time_s:.2f}s")
            print(f"  2. Encoding & prep:      {stt_res.encode_time_s:.4f}s")
            print(f"  3. Groq Whisper API:     {stt_res.api_time_s:.2f}s")
            print(f"  Total STT Latency:       {stt_res.latency_ms:.1f} ms")

            candidate_text = stt_res.transcript if stt_res.is_speech_detected else "."
            print(f"[Candidate Heard]: {candidate_text}")

            timings["stt_time"] = stt_res.latency_ms / 1000.0

            # Delete audio file if not requested to save
            if not args.save_audio and os.path.exists(in_wav):
                try:
                    os.remove(in_wav)
                except Exception:
                    pass

        # Process candidate input
        t0_llm = time.perf_counter()
        reply, is_finished = engine.process_candidate_turn(candidate_text, timings=timings)
        llm_time = time.perf_counter() - t0_llm
        timings["llm_time"] = llm_time

        print(f"\n[Interviewer]: {reply}")
        print(f"[LLM Latency]: {llm_time:.2f}s")

        if not args.text:
            t0_tts = time.perf_counter()
            audio_out = os.path.join(data_dir, f"interviewer_turn_{engine.turn_order}.mp3")
            await tts_adapter.synthesize(reply, voice=voice, output_path=audio_out)
            tts_time = time.perf_counter() - t0_tts
            timings["tts_time"] = tts_time
            print(f"[TTS Latency]: {tts_time:.2f}s")
            try:
                os.startfile(audio_out)
            except Exception:
                pass

            if not args.save_audio and os.path.exists(audio_out):
                pass # kept temporarily for playback

    # Step 4: Final Evaluation
    print("\n" + "=" * 70)
    print(f"INTERVIEW COMPLETED - GENERATING EVALUATION ({settings.evaluation_model})...")
    print("=" * 70)

    try:
        report = evaluator.evaluate(
            session_id=session_id,
            role=args.role,
            level=args.level,
            language=args.lang,
            history=engine.history,
            db_session=db
        )

        print("\n" + "=" * 70)
        print("CANDIDATE PERFORMANCE EVALUATION REPORT")
        print("=" * 70)
        print(f"Overall Score:               {report.scores.overall}/10")
        print(f"Communication Clarity:       {report.scores.communication_clarity}/10")
        print(f"Language Fluency:            {report.scores.language_fluency}/10")
        print(f"Content & Examples:          {report.scores.content_and_examples}/10")
        print(f"Confidence & Structure:      {report.scores.confidence_and_structure}/10")
        print(f"Relevance:                   {report.scores.relevance}/10")

        print("\n--- Top 3 Strengths ---")
        for i, s in enumerate(report.strengths, start=1):
            print(f"{i}. {s}")

        print("\n--- Top 3 Areas for Improvement ---")
        for i, imp in enumerate(report.improvements, start=1):
            print(f"{i}. {imp}")

        print("\n--- Targeted Feedback on Weakest Answer ---")
        print(f"Weakest Question:           \"{report.weakest_question}\"")
        print(f"Candidate Original Answer:  \"{report.candidate_original_answer}\"")
        print(f"\nExemplary STAR Rewritten Answer:\n\"{report.rewritten_better_answer}\"")
        print("=" * 70 + "\n")

    except Exception as e:
        print(f"[Evaluation Error]: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI Voice Mock Interviewer CLI")
    parser.add_argument("--role", default="Sales Executive", help="Role (e.g. 'Sales Executive', 'Software Developer')")
    parser.add_argument("--level", default="fresher", choices=["fresher", "1-3 years", "senior"], help="Seniority level")
    parser.add_argument("--lang", default="en", choices=["en", "hi"], help="Language ('en' or 'hi')")
    parser.add_argument("--questions", type=int, default=6, help="Number of main questions")
    parser.add_argument("--text", action="store_true", help="Run in text mode (typing answers)")
    parser.add_argument("--save-audio", action="store_true", help="Retain audio wav/mp3 files on disk")
    args = parser.parse_args()

    asyncio.run(run_cli_interview(args))
