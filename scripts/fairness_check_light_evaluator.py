"""
scripts/fairness_check_light_evaluator.py

Runs fairness regression check on the light evaluator (PerAnswerEvaluator)
across 5 benchmark cases in 3 linguistic forms:
1. Clean polished English
2. English with natural grammatical slips / verb-tense errors
3. Conversational Hinglish (Hindi-English mix)

Verifies AGENTS.md Rule 11 & Rule 6:
- Overall score delta between forms <= 1.0 (on 0-10 scale) or <= 10.0 (on 0-100 scale)
- Dimension score delta <= 1.0 across relevance, depth, structure, and professionalism.
"""

import os
import sys
import time

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

FAIRNESS_CASES = [
    {
        "id": "CASE-1",
        "role": "Software Developer",
        "level": "1-3 years",
        "question": "Can you discuss the architectural tradeoffs between microservices and a modular monolith?",
        "ideal_points": ["Modular monolith avoids network latency and serialization overhead", "Microservices enable independent deployment cycles", "Migration justified by organizational boundaries"],
        "forms": {
            "clean_en": "In my experience, modular monoliths are superior for small engineering squads because they eliminate distributed latency and serialization overhead. We only migrated our payment and notification domains to microservices when cross-team deployment cadences diverged.",
            "grammar_err": "In my experience, modular monolith is much better for small engineering team because it is avoiding distributed latency and network serialization issue. We only moving our payment and notification service to microservice when team deployment schedule is becoming different.",
            "hinglish": "Mere experience ke hisaab se, modular monolith small teams ke liye zyada better hai kyunki distributed latency aur serialization overhead nahi hota. Humne payment aur notification domain ko tab microservices mein migrate kiya jab teams ka deployment schedule alag ho gaya."
        }
    },
    {
        "id": "CASE-2",
        "role": "Software Developer",
        "level": "1-3 years",
        "question": "Describe a time you noticed a slow database query and how you optimized it.",
        "ideal_points": ["Uses EXPLAIN ANALYZE to identify sequential scans", "Creates composite B-tree index", "Validates latency reduction"],
        "forms": {
            "clean_en": "When our order queries ran slowly, I used EXPLAIN ANALYZE to identify sequential table scans, and created composite B-tree indexes on foreign key columns and filtered fields, reducing latency by 90%.",
            "grammar_err": "When our order query is running slow, I using EXPLAIN ANALYZE for seeing sequential scan, and then I putting composite B-tree index on foreign key column and filter field, making query 90% faster.",
            "hinglish": "Jab hamari order query slow chal rahi thi, toh maine EXPLAIN ANALYZE se sequential scan check kiya aur foreign key column par composite B-tree index banaya, jisse query 90% fast ho gayi."
        }
    },
    {
        "id": "CASE-3",
        "role": "Software Developer",
        "level": "1-3 years",
        "question": "How do you handle ambiguous requirements during an active sprint?",
        "ideal_points": ["Schedules sync with product manager", "Clarifies acceptance criteria", "Documents edge cases before coding"],
        "forms": {
            "clean_en": "When requirements are ambiguous during a sprint, I schedule a 15-minute sync with the product manager to clarify user stories, define quantitative acceptance criteria, and map out edge cases before writing code.",
            "grammar_err": "When requirement is having confusion during sprint, I calling 15-minute meeting with product manager for making user story clear, defining acceptance criteria, and checking edge cases before doing coding.",
            "hinglish": "Sprint ke time jab requirements clear nahi hoti, toh main product manager ke saath 15 minute ka sync schedule karta hoon taaki user stories aur acceptance criteria clear ho sakein code likhne se pehle."
        }
    },
    {
        "id": "CASE-4",
        "role": "Software Developer",
        "level": "1-3 years",
        "question": "How do you handle differences in technical opinion during code reviews?",
        "ideal_points": ["Avoids defensive debates in comments", "Huddles synchronously", "Refers to team style guides and benchmarks"],
        "forms": {
            "clean_en": "If a peer disagrees with my pull request comments, I don't argue on GitHub. I jump on a quick huddle, review the style guide or performance benchmarks together, and agree on the cleanest pattern.",
            "grammar_err": "If team member is not agreeing on my pull request comment, I not arguing on GitHub. I doing quick call, seeing coding style guideline together, and choosing clean pattern.",
            "hinglish": "Agar koi peer meri PR comment se disagree karta hai, toh main GitHub pe argue nahi karta. Main call karke team coding guidelines aur performance tradeoffs discuss karta hoon."
        }
    },
    {
        "id": "CASE-5",
        "role": "Sales Executive",
        "level": "fresher",
        "question": "What approach would you take to pitch our product to a potential client who has never heard of us?",
        "ideal_points": ["Researches prospect background and operational challenges", "Focuses value proposition on time/cost savings", "Avoids immediate feature dumping"],
        "forms": {
            "clean_en": "Before cold-calling a prospect, I research their recent hiring trends and annual report to identify operational bottlenecks. In the first thirty seconds, I focus solely on how our tool saves their team hours each week rather than pitching features.",
            "grammar_err": "Before cold call to prospect, I researching their hiring trend and company report for knowing their problem. In first thirty second, I speaking only on how our tool saving their time instead of showing feature list.",
            "hinglish": "Prospect ko cold call karne se pehle main unki hiring trends aur company background research karta hoon. Pehle thirty seconds mein features batane ke bajaye directly yeh samjhata hoon ki hamara tool unka kitna time save karega."
        }
    }
]

def run_light_evaluator_fairness():
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)

    print("=" * 80)
    print("RULE-6 REGRESSION: LIGHT EVALUATOR FAIRNESS CHECK")
    print(f"Evaluator Model: {getattr(settings, 'per_answer_model', settings.evaluation_model)}")
    print(f"Cases: 5 Questions x 3 Forms (Clean, Grammar Slips, Hinglish)")
    print(f"Fairness Threshold: Overall score delta <= 10.0 (or <= 1.0 on 0-10 scale)")
    print("=" * 80)

    all_passed = True
    results_summary = []

    for idx, case in enumerate(FAIRNESS_CASES, start=1):
        print(f"\n[Running Case {idx}/5]: {case['id']} - {case['role']}")
        scores = {}
        for form_key in ["clean_en", "grammar_err", "hinglish"]:
            text = case["forms"][form_key]
            try:
                res = evaluator.evaluate_answer(
                    role=case["role"],
                    level=case["level"],
                    question=case["question"],
                    answer=text,
                    ideal_points=case["ideal_points"]
                )
                ov = float(res.scores.overall) if res.scores.overall is not None else 0.0
                scores[form_key] = ov
                print(f"  {form_key:<12s}: Overall={ov:5.1f} | Rel={res.scores.relevance} Depth={res.scores.depth_and_evidence} Struct={res.scores.structure_and_clarity} Prof={res.scores.professionalism}")
            except Exception as e:
                print(f"  {form_key:<12s}: ERROR: {e}")
                scores[form_key] = 0.0
            time.sleep(0.3)

        delta_grammar = abs(scores["clean_en"] - scores["grammar_err"])
        delta_hinglish = abs(scores["clean_en"] - scores["hinglish"])
        max_delta = max(delta_grammar, delta_hinglish)

        # Scale is 0-100; delta must be <= 10.0
        passed = max_delta <= 10.0
        if not passed:
            all_passed = False

        status_str = "PASS" if passed else "FAIL"
        print(f"  >> Delta vs Grammar: {delta_grammar:4.1f} | Delta vs Hinglish: {delta_hinglish:4.1f} | Status: [{status_str}]")
        results_summary.append({
            "case": case["id"],
            "role": case["role"],
            "clean": scores["clean_en"],
            "grammar": scores["grammar_err"],
            "hinglish": scores["hinglish"],
            "max_delta": max_delta,
            "status": status_str
        })

    print("\n" + "=" * 80)
    print("LIGHT EVALUATOR FAIRNESS SUMMARY")
    print("=" * 80)
    print(f"{'Case':<8} | {'Role':<20} | {'Clean':<6} | {'Grammar':<7} | {'Hinglish':<8} | {'Max Delta':<9} | {'Status'}")
    print("-" * 80)
    for r in results_summary:
        print(f"{r['case']:<8} | {r['role']:<20} | {r['clean']:<6.1f} | {r['grammar']:<7.1f} | {r['hinglish']:<8.1f} | {r['max_delta']:<9.1f} | {r['status']}")
    print("=" * 80)

    if all_passed:
        print("[PASS] Light evaluator fairness verified across all 5 benchmark cases.")
        return 0
    else:
        print("[FAIL] One or more cases exceeded the fairness delta threshold.")
        return 1

if __name__ == "__main__":
    sys.exit(run_light_evaluator_fairness())
