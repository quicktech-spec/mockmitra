import os
import sys
import time

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator, likert_1_5_to_0_10
from backend.audio.stt import GroqSTTAdapter

FIXTURES_DIR = os.path.join(project_root, "data", "voice_fixtures", "customer_support")
QUESTION = "How do you de-escalate an upset or angry customer who threatens to cancel their subscription?"
IDEAL_POINTS = [
    "Active listening without interrupting",
    "Validates customer frustration and takes personal ownership",
    "Investigates root cause using logs or account history",
    "Provides clear timeline and follow-up commitment"
]

def main():
    settings = load_settings()
    stt = GroqSTTAdapter(settings=settings)
    evaluator = PerAnswerEvaluator(settings=settings)

    fixtures = ["cs_strong.wav", "cs_mediocre.wav", "cs_weak.wav", "cs_offtopic.wav"]
    results = {}

    print("=== LIVE CS FIXTURES ORDERING TEST (4 fixtures, 1 call each, paced) ===")
    for idx, fn in enumerate(fixtures, start=1):
        path = os.path.join(FIXTURES_DIR, fn)
        with open(path, "rb") as f:
            audio_bytes = f.read()

        t0_stt = time.perf_counter()
        stt_res = stt.transcribe(audio_bytes, language="en")
        stt_dur = time.perf_counter() - t0_stt
        transcript = stt_res.transcript
        print(f"\n[{idx}/4] Fixture: {fn}")
        print(f"  Transcript ({stt_dur:.2f}s): \"{transcript}\"")

        # Pacing pause before evaluator call
        time.sleep(2.0)

        t0_eval = time.perf_counter()
        eval_res = evaluator.evaluate_answer(
            role="Customer Support",
            level="1-3 years",
            question=QUESTION,
            answer=transcript,
            ideal_points=IDEAL_POINTS,
            allow_fallback=True
        )
        eval_dur = time.perf_counter() - t0_eval

        d_rel = likert_1_5_to_0_10(eval_res.scores.relevance)
        d_dep = likert_1_5_to_0_10(eval_res.scores.depth_and_evidence)
        d_st = likert_1_5_to_0_10(eval_res.scores.structure_and_clarity)
        d_pr = likert_1_5_to_0_10(eval_res.scores.professionalism)
        mean_scale10 = round((d_rel + d_dep + d_st + d_pr) / 4.0, 1)
        scale100 = round(mean_scale10 * 10.0, 1)

        results[fn] = {
            "transcript": transcript,
            "dimensions_likert": {
                "relevance": eval_res.scores.relevance,
                "depth_and_evidence": eval_res.scores.depth_and_evidence,
                "structure_and_clarity": eval_res.scores.structure_and_clarity,
                "professionalism": eval_res.scores.professionalism,
            },
            "dimensions_10": {
                "relevance": d_rel,
                "depth_and_evidence": d_dep,
                "structure_and_clarity": d_st,
                "professionalism": d_pr,
            },
            "mean_10": mean_scale10,
            "score_100": scale100,
            "model_used": eval_res.model_used,
            "had_fallback": eval_res.had_fallback,
            "eval_duration_s": round(eval_dur, 2)
        }
        print(f"  Model: {eval_res.model_used} (fallback={eval_res.had_fallback})")
        print(f"  Likert (1-5): Rel={eval_res.scores.relevance}, Dep={eval_res.scores.depth_and_evidence}, Str={eval_res.scores.structure_and_clarity}, Prof={eval_res.scores.professionalism}")
        print(f"  Scale 0-10:   Rel={d_rel}, Dep={d_dep}, Str={d_st}, Prof={d_pr} -> Mean: {mean_scale10}/10 ({scale100}/100)")

        # Pacing between turns to prevent 429
        time.sleep(3.0)

    print("\n" + "=" * 80)
    print("LIVE CS FIXTURE STRATIFICATION SUMMARY:")
    print("=" * 80)
    print(f"  1. Strong:    {results['cs_strong.wav']['score_100']:.1f}/100 ({results['cs_strong.wav']['mean_10']}/10)")
    print(f"  2. Mediocre:  {results['cs_mediocre.wav']['score_100']:.1f}/100 ({results['cs_mediocre.wav']['mean_10']}/10)")
    print(f"  3. Weak:      {results['cs_weak.wav']['score_100']:.1f}/100 ({results['cs_weak.wav']['mean_10']}/10)")
    print(f"  4. Off-topic: {results['cs_offtopic.wav']['score_100']:.1f}/100 ({results['cs_offtopic.wav']['mean_10']}/10)")
    print("=" * 80)

    s_strong = results['cs_strong.wav']['score_100']
    s_med = results['cs_mediocre.wav']['score_100']
    s_weak = results['cs_weak.wav']['score_100']
    s_off = results['cs_offtopic.wav']['score_100']

    assert s_strong > s_med, f"Strong ({s_strong}) must score above Mediocre ({s_med})"
    assert s_med > s_weak, f"Mediocre ({s_med}) must score above Weak ({s_weak})"
    assert s_weak >= s_off, f"Weak ({s_weak}) must score at or above Off-topic ({s_off})"
    print("\nSTRATIFICATION ASSERTION: STRICT PASS (Strong > Mediocre > Weak >= Off-topic)")

if __name__ == "__main__":
    main()
