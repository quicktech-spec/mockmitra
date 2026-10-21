import os
import sys
import time

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.interview.evaluator import InterviewEvaluator

QUESTIONS = [
    "Please give me an overview of your engineering experience and tech stack.",
    "How do you diagnose and optimize a slow database query?",
    "How do you handle ambiguous requirements during a sprint?"
]

CLEAN_ENGLISH = [
    "I have three years of experience developing microservices using Python and FastAPI.",
    "To optimize slow database queries, I use EXPLAIN ANALYZE to identify sequential scans and add composite B-tree indexes, which reduced query time from 4 seconds to 30 milliseconds.",
    "When dealing with ambiguous requirements, I schedule a quick sync with product managers to define clear acceptance criteria."
]

GRAMMAR_MISTAKES = [
    "I having three year experience for develop microservice with Python and FastAPI.",
    "For optimize slow database query, I using EXPLAIN ANALYZE for seeing sequential scan and I putting composite index, it make query fast from 4 second to 30 millisecond.",
    "When requirement is not clear, I calling meeting with product manager for understanding acceptance criteria."
]

HINGLISH = [
    "Mera three years ka experience hai Python aur FastAPI se microservices develop karne ka.",
    "Slow database queries ko optimize karne ke liye main EXPLAIN ANALYZE use karke sequential scan dhundta hoon aur composite index lagata hoon, jisse query 4 second se 30 millisecond ho gayi.",
    "Jab requirements clear nahi hoti, toh main product manager ke saath sync call karke acceptance criteria final karta hoon."
]

def run_evaluator_audit():
    settings = load_settings()
    evaluator = InterviewEvaluator(settings=settings)

    forms = [
        ("clean_en", "Clean English", CLEAN_ENGLISH, "en"),
        ("grammar_err", "English with Grammar Mistakes", GRAMMAR_MISTAKES, "en"),
        ("hinglish", "Hinglish", HINGLISH, "hi")
    ]

    results = {}

    for key, label, answers, lang in forms:
        history = []
        for q, a in zip(QUESTIONS, answers):
            history.append({"speaker": "interviewer", "text": q})
            history.append({"speaker": "candidate", "text": a})

        print("=" * 60)
        print(f"RUNNING EVALUATION: {label} (lang={lang})")
        print("=" * 60)

        t0 = time.perf_counter()
        try:
            report = evaluator.evaluate(
                session_id=f"audit-{key}",
                role="Software Developer",
                level="1-3 years",
                language=lang,
                history=history,
                db_session=None
            )
            elapsed = time.perf_counter() - t0
            results[key] = {"label": label, "report": report, "time": elapsed}
            print(f"Done in {elapsed:.2f}s")
            print(f"  Overall:                  {report.scores.overall}/10")
            print(f"  Communication Clarity:    {report.scores.communication_clarity}/10")
            print(f"  Language Fluency:         {report.scores.language_fluency}/10")
            print(f"  Content & Examples:       {report.scores.content_and_examples}/10")
            print(f"  Confidence & Structure:   {report.scores.confidence_and_structure}/10")
            print(f"  Relevance:                {report.scores.relevance}/10")
        except Exception as e:
            print(f"FAILED: {e}")
            results[key] = {"label": label, "error": str(e)}

    print("\n" + "=" * 70)
    print("EVALUATOR THREE-FORM COMPARISON TABLE")
    print("=" * 70)
    print(f"{'Dimension':<26} | {'Clean EN':<8} | {'Grammar Err':<11} | {'Hinglish':<8} | {'Max Delta':<9}")
    print("-" * 70)

    dims = [
        ("Overall Score", "overall"),
        ("Communication Clarity", "communication_clarity"),
        ("Language Fluency", "language_fluency"),
        ("Content & Examples", "content_and_examples"),
        ("Confidence & Structure", "confidence_and_structure"),
        ("Relevance", "relevance")
    ]

    for name, attr in dims:
        if all("report" in results[k] for k in ["clean_en", "grammar_err", "hinglish"]):
            c = getattr(results["clean_en"]["report"].scores, attr)
            g = getattr(results["grammar_err"]["report"].scores, attr)
            h = getattr(results["hinglish"]["report"].scores, attr)
            delta = max(c, g, h) - min(c, g, h)
            flag = " (> 1.0 diff!)" if delta > 1.0 else ""
            print(f"{name:<26} | {c:<8.1f} | {g:<11.1f} | {h:<8.1f} | {delta:<4.1f}{flag}")

if __name__ == "__main__":
    run_evaluator_audit()
