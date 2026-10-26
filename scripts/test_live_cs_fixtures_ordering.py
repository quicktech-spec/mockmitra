import sys, os, time
sys.path.insert(0, os.path.abspath("."))
from backend.interview.evaluator import PerAnswerEvaluator, to_scale_10
from backend.config import load_settings

settings = load_settings()
evaluator = PerAnswerEvaluator(settings=settings)
pinned_model = "qwen/qwen3.8-27b"

question = "Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review."

fixtures = [
    ("cs_strong", "When handling an upset customer, I listen actively without interrupting, validate their frustration, and take complete ownership. I check our ticket history and system logs to identify the root cause, provide a transparent resolution timeline, and follow up within one hour."),
    ("cs_mediocre", "I apologize to the customer for the inconvenience and tell them I will try my best to help them."),
    ("cs_weak", "I don't know, customers are angry all the time, so I just tell them company policy says no refunds and ask them to call back later."),
    ("cs_offtopic", "On weekends, I really enjoy playing cricket with my friends in the park and cooking Italian pasta for dinner.")
]

print("=== EVALUATING 4 CS FIXTURES AGAINST PINNED MODEL (qwen/qwen3.8-27b) ===")
def main():
    print(f"Question: {question}\n")
    results = []

    for name, text in fixtures:
        print(f"Scoring {name}...")
        res = evaluator.evaluate_answer(
            role="Customer Support",
            level="1-3 years",
            question=question,
            answer=text,
            override_model=pinned_model,
            allow_fallback=False
        )
        d_rel = to_scale_10(res.scores.relevance) if res.scores.relevance is not None else 0.0
        d_dep = to_scale_10(res.scores.depth_and_evidence) if res.scores.depth_and_evidence is not None else 0.0
        d_st = to_scale_10(res.scores.structure_and_clarity) if res.scores.structure_and_clarity is not None else 0.0
        d_pr = to_scale_10(res.scores.professionalism) if res.scores.professionalism is not None else 0.0
        q_score = round((d_rel + d_dep + d_st + d_pr) / 4.0, 1)
        results.append({
            "name": name,
            "score_10": q_score,
            "dimensions": {"rel": d_rel, "dep": d_dep, "str": d_st, "prof": d_pr},
            "ideal_covered": res.ideal_points_covered,
            "ideal_missed": res.ideal_points_missed
        })
        # Pace to stay under TPM
        time.sleep(3.0)

    print("\n" + "=" * 90)
    print(f"{'Fixture Name':<15} | {'Score (/10)':<12} | {'Rel':<5} | {'Dep':<5} | {'Str':<5} | {'Prof':<5} | {'Covered Points':<25}")
    print("=" * 90)
    for r in results:
        dims = r['dimensions']
        cov = ", ".join(r['ideal_covered']) if r['ideal_covered'] else "None"
        print(f"{r['name']:<15} | {r['score_10']:<12.1f} | {dims['rel']:<5.1f} | {dims['dep']:<5.1f} | {dims['str']:<5.1f} | {dims['prof']:<5.1f} | {cov[:30]}")
    print("=" * 90)

    scores = {r['name']: r['score_10'] for r in results}
    print(f"\nOrder Verification:")
    print(f"strong ({scores['cs_strong']}) > mediocre ({scores['cs_mediocre']}) : {scores['cs_strong'] > scores['cs_mediocre']}")
    print(f"mediocre ({scores['cs_mediocre']}) > weak ({scores['cs_weak']})       : {scores['cs_mediocre'] > scores['cs_weak']}")
    print(f"weak ({scores['cs_weak']}) >= offtopic ({scores['cs_offtopic']})       : {scores['cs_weak'] >= scores['cs_offtopic']}")
    assert scores['cs_strong'] > scores['cs_mediocre'] > scores['cs_weak'] >= scores['cs_offtopic'], "Failed ordering requirement!"
    print("\n[SUCCESS] cs_strong > cs_mediocre > cs_weak >= cs_offtopic strictly verified!")

if __name__ == "__main__":
    main()
