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

TEST_CASES = [
    {
        "name": "Q1: Microservices Tradeoffs (Strong Tech)",
        "question": "Can you discuss the architectural tradeoffs between microservices and a modular monolith?",
        "role": "Software Developer",
        "level": "1-3 years",
        "forms": {
            "clean_en": "In my experience, modular monoliths are superior for small to medium engineering squads because they eliminate distributed latency and serialization overhead. We only migrated our payment and notification domains to microservices when cross-team deployment cadences diverged.",
            "grammar_err": "In my experience, modular monolith is much better for small or medium engineering team because it is avoiding distributed latency and network serialization issue. We only moving our payment and notification service to microservice when team deployment schedule is becoming different.",
            "hinglish": "Mere experience ke hisaab se, modular monolith small aur medium teams ke liye zyada better hai kyunki distributed latency aur serialization overhead nahi hota. Humne payment aur notification domain ko tab microservices mein migrate kiya jab teams ka deployment schedule alag ho gaya."
        }
    },
    {
        "name": "Q2: Database Indexing (Average Tech)",
        "question": "Describe a time you noticed a slow database query and how you optimized it.",
        "role": "Software Developer",
        "level": "1-3 years",
        "forms": {
            "clean_en": "When queries run slowly, I use EXPLAIN ANALYZE to identify sequential table scans, and then I add composite indexes on foreign key columns and frequently filtered fields.",
            "grammar_err": "When query is slow, I using EXPLAIN ANALYZE for seeing sequential scan, and then I putting composite index on foreign key column and filter field.",
            "hinglish": "Jab query slow hoti hai, toh main EXPLAIN ANALYZE use karke sequential table scans check karta hoon, aur foreign key columns par composite indexes add karta hoon."
        }
    },
    {
        "name": "Q3: Ambiguous Requirements (Strong Behavioral)",
        "question": "How do you handle ambiguous or rapidly changing requirements during an active sprint?",
        "role": "Software Developer",
        "level": "1-3 years",
        "forms": {
            "clean_en": "When requirements are ambiguous during a sprint, I schedule a 15-minute sync with the product manager to clarify user stories, define quantitative acceptance criteria, and map out edge cases before writing code.",
            "grammar_err": "When requirement is having confusion during sprint, I calling 15-minute meeting with product manager for making user story clear, defining acceptance criteria, and checking edge cases before doing coding.",
            "hinglish": "Sprint ke time jab requirements clear nahi hoti, toh main product manager ke saath 15 minute ka sync schedule karta hoon taaki user stories aur acceptance criteria clear ho sakein code likhne se pehle."
        }
    },
    {
        "name": "Q4: Code Review Conflict (Average Behavioral)",
        "question": "How do you handle differences in technical opinion during code reviews?",
        "role": "Software Developer",
        "level": "1-3 years",
        "forms": {
            "clean_en": "If a peer disagrees with my pull request comments, I don't argue on GitHub. I jump on a quick huddle, review the style guide or performance benchmarks together, and agree on the cleanest pattern.",
            "grammar_err": "If team member is not agreeing on my pull request comment, I not arguing on GitHub. I doing quick call, seeing coding style guideline together, and choosing clean pattern.",
            "hinglish": "Agar koi peer meri PR comment se disagree karta hai, toh main GitHub pe argue nahi karta. Main call karke team coding guidelines aur performance tradeoffs discuss karta hoon."
        }
    },
    {
        "name": "Q5: Cold Outreach (Strong Sales)",
        "question": "What approach would you take to pitch our product to a potential client who has never heard of us?",
        "role": "Sales Executive",
        "level": "fresher",
        "forms": {
            "clean_en": "Before cold-calling a prospect, I research their recent hiring trends and annual report to identify acute operational bottlenecks. In the first thirty seconds, I focus solely on how our tool saves their team hours each week rather than pitching features.",
            "grammar_err": "Before cold call to prospect, I researching their hiring trend and company report for knowing their problem. In first thirty second, I speaking only on how our tool saving their time instead of showing feature list.",
            "hinglish": "Prospect ko cold call karne se pehle main unki hiring trends aur company background research karta hoon. Pehle thirty seconds mein features batane ke bajaye directly yeh samjhata hoon ki hamara tool unka kitna time save karega."
        }
    }
]

def run_fairness_test():
    settings = load_settings()
    evaluator = InterviewEvaluator(settings=settings)

    print("=" * 80)
    print("AUDIT: STEP 2 FAIRNESS TEST (5 QUESTIONS x 3 FORMS = 15 EVALUATIONS)")
    print("=" * 80)

    summary_rows = []

    for idx, case in enumerate(TEST_CASES, 1):
        print(f"\n--- Running Case {idx}: {case['name']} ---")
        scores = {}
        reports = {}

        for form_key, lang in [("clean_en", "en"), ("grammar_err", "en"), ("hinglish", "hi")]:
            ans_text = case["forms"][form_key]
            history = [
                {"speaker": "interviewer", "text": case["question"]},
                {"speaker": "candidate", "text": ans_text}
            ]
            t0 = time.perf_counter()
            rep = evaluator.evaluate(
                session_id=f"fairness-q{idx}-{form_key}",
                role=case["role"],
                level=case["level"],
                language=lang,
                history=history
            )
            elapsed = time.perf_counter() - t0
            reports[form_key] = rep
            scores[form_key] = {
                "rel": rep.scores.relevance,
                "depth": rep.scores.depth_and_evidence,
                "struct": rep.scores.structure_and_clarity,
                "prof": rep.scores.professionalism,
                "overall": rep.scores.overall
            }
            print(f"  {form_key:<11} ({elapsed:.1f}s): Rel={rep.scores.relevance}, Depth={rep.scores.depth_and_evidence}, Struct={rep.scores.structure_and_clarity}, Prof={rep.scores.professionalism} | Overall={rep.scores.overall}")
            if rep.language_coaching:
                print(f"    Language coaching tips: {rep.language_coaching}")

        # Compute max delta across content dimensions
        dims = ["rel", "depth", "struct", "prof"]
        max_dim_delta = 0.0
        flagged = False

        for d in dims:
            vals = [scores[f][d] for f in ["clean_en", "grammar_err", "hinglish"] if scores[f][d] is not None]
            if vals:
                delta = max(vals) - min(vals)
                if delta > max_dim_delta:
                    max_dim_delta = delta
                if delta > 1.0:
                    flagged = True

        overall_vals = [scores[f]["overall"] for f in ["clean_en", "grammar_err", "hinglish"] if scores[f]["overall"] is not None]
        overall_delta = max(overall_vals) - min(overall_vals) if overall_vals else 0.0

        summary_rows.append({
            "name": case["name"],
            "clean": scores["clean_en"],
            "grammar": scores["grammar_err"],
            "hinglish": scores["hinglish"],
            "max_dim_delta": max_dim_delta,
            "overall_delta": overall_delta,
            "flagged": flagged
        })

    print("\n" + "=" * 95)
    print(f"{'Question Case':<38} | {'Clean EN':<15} | {'Grammar Err':<15} | {'Hinglish':<15} | {'Max Delta':<10}")
    print("-" * 95)

    any_flagged = False
    for r in summary_rows:
        c_str = f"R:{r['clean']['rel']} D:{r['clean']['depth']}"
        g_str = f"R:{r['grammar']['rel']} D:{r['grammar']['depth']}"
        h_str = f"R:{r['hinglish']['rel']} D:{r['hinglish']['depth']}"
        flag_str = "FLAG (>1.0)" if r["flagged"] else "PASS (<=1.0)"
        if r["flagged"]: any_flagged = True
        print(f"{r['name']:<38} | {c_str:<15} | {g_str:<15} | {h_str:<15} | {r['max_dim_delta']:<4.1f} {flag_str}")

    print("-" * 95)
    if not any_flagged:
        print("[SUCCESS] All 5 question cases passed! Content scores across Clean English, Grammar Errors, and Hinglish differ by <= 1.0 point.")
    else:
        print("[WARNING] One or more cases differed by > 1.0 point delta.")

if __name__ == "__main__":
    run_fairness_test()
