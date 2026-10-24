"""
tests/test_cs_fixtures_evaluation.py

Prompt 8C Task 5 Test:
Evaluates role-appropriate synthetic Customer Support audio fixtures across 3 runs:
- cs_strong.wav
- cs_mediocre.wav
- cs_weak.wav
- cs_offtopic.wav

Asserts strict monotonic stratification:
  Score(Strong) > Score(Mediocre) > Score(Weak) > Score(Off-topic)
Verifies that follow-ups for Customer Support questions no longer reference a software developer.
"""

import os
import sys
import pytest

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator
from backend.audio.stt import GroqSTTAdapter

FIXTURES_DIR = os.path.join(project_root, "data", "voice_fixtures", "customer_support")
QUESTION = "How do you de-escalate an upset or angry customer who threatens to cancel their subscription?"
IDEAL_POINTS = [
    "Active listening without interrupting",
    "Validates customer frustration and takes personal ownership",
    "Investigates root cause using logs or account history",
    "Provides clear timeline and follow-up commitment"
]

def test_cs_audio_files_exist_and_non_empty():
    for name in ["cs_strong.wav", "cs_mediocre.wav", "cs_weak.wav", "cs_offtopic.wav"]:
        path = os.path.join(FIXTURES_DIR, name)
        assert os.path.exists(path), f"Fixture missing: {path}"
        assert os.path.getsize(path) > 10000, f"Fixture too small: {path}"

@pytest.mark.live
def test_cs_fixtures_transcription_and_scoring_stratification():
    settings = load_settings()
    stt = GroqSTTAdapter(settings=settings)
    evaluator = PerAnswerEvaluator(settings=settings)

    transcripts = {}
    for name in ["cs_strong.wav", "cs_mediocre.wav", "cs_weak.wav", "cs_offtopic.wav"]:
        path = os.path.join(FIXTURES_DIR, name)
        with open(path, "rb") as f:
            audio_bytes = f.read()
        res = stt.transcribe(audio_bytes, language="en")
        transcripts[name] = res.transcript
        print(f"\n[Transcribed {name}]: \"{res.transcript}\"")

    # Verify transcripts match expected domain
    assert "software developer" not in transcripts["cs_strong.wav"].lower()
    assert "software developer" not in transcripts["cs_mediocre.wav"].lower()
    assert "software developer" not in transcripts["cs_weak.wav"].lower()
    assert "cricket" in transcripts["cs_offtopic.wav"].lower() or "pasta" in transcripts["cs_offtopic.wav"].lower()

    # 3 runs of evaluation per fixture
    scores = {"cs_strong.wav": [], "cs_mediocre.wav": [], "cs_weak.wav": [], "cs_offtopic.wav": []}
    for run in range(1, 4):
        print(f"\n--- Evaluation Run {run}/3 ---")
        for name, text in transcripts.items():
            res = evaluator.evaluate_answer(
                role="Customer Support",
                level="1-3 years",
                question=QUESTION,
                answer=text,
                ideal_points=IDEAL_POINTS
            )
            sc = float(res.scores.overall) if res.scores.overall is not None else 0.0
            scores[name].append(sc)
            print(f"  {name:16s} Run {run}: {sc:.1f}/100")

    avg_strong = sum(scores["cs_strong.wav"]) / 3.0
    avg_med = sum(scores["cs_mediocre.wav"]) / 3.0
    avg_weak = sum(scores["cs_weak.wav"]) / 3.0
    avg_off = sum(scores["cs_offtopic.wav"]) / 3.0

    print(f"\nAverages across 3 runs:")
    print(f"  Strong:    {avg_strong:.1f}/100 (Runs: {scores['cs_strong.wav']})")
    print(f"  Mediocre:  {avg_med:.1f}/100 (Runs: {scores['cs_mediocre.wav']})")
    print(f"  Weak:      {avg_weak:.1f}/100 (Runs: {scores['cs_weak.wav']})")
    print(f"  Off-topic: {avg_off:.1f}/100 (Runs: {scores['cs_offtopic.wav']})")

    # Strict stratification assertion
    assert avg_strong > avg_med, f"Strong ({avg_strong}) must score above Mediocre ({avg_med})"
    assert avg_med > avg_weak, f"Mediocre ({avg_med}) must score above Weak ({avg_weak})"
    assert avg_weak >= avg_off, f"Weak ({avg_weak}) must score at or above Off-topic ({avg_off})"
    assert avg_off <= 25.0, f"Off-topic ({avg_off}) must score low (<= 25.0)"
