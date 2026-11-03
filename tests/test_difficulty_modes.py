import os
import json
import logging
import pytest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.interview.engine import InterviewEngine
from backend.interview.planner import InterviewPlanner
from backend.interview.evaluator import (
    EvaluationReport,
    ScoreBreakdown,
    PerAnswerEvaluation,
    _finalize_evaluation_report
)
from backend.interview.reporter import format_session_markdown, save_session_report
from backend.server import app

@pytest.fixture
def mock_settings():
    return Settings(
        groq_api_key="mock-key-dummy",
        live_chat_model="qwen/qwen3.8-27b"
    )

def test_fixed_difficulty_modes_level_pinning(mock_settings):
    """
    TEST (1): Fixed easy/medium/hard produce only that level across N=6.
    Even with varying answer scores, question difficulty never departs from the fixed level.
    """
    mode_configs = [
        ("easy", 1, "fresher"),
        ("medium", 2, "1-3 years"),
        ("hard", 3, "senior")
    ]

    for mode, expected_diff, bank_level in mode_configs:
        engine = InterviewEngine(
            session_id=f"test-fixed-{mode}",
            role="Software Developer",
            total_main_questions=6,
            difficulty_mode=mode,
            settings=mock_settings
        )

        # 1. Warm-up
        warmup = engine.start_interview()
        assert engine.state == "warm_up"
        assert engine.current_difficulty == expected_diff

        recorded_questions = []

        # Warm-up answer -> advance to Q1
        q1, fin = engine.process_candidate_turn("I am a candidate with solid engineering background.")
        assert fin is False
        assert engine.state == "main_question"
        assert engine.current_difficulty == expected_diff
        recorded_questions.append((1, engine.current_difficulty, q1))

        # Main questions 1 through 6
        for q_idx in range(1, 6):
            # Answer main question -> triggers follow-up
            # Alternate high and low scoring responses to attempt difficulty change
            sample_answer = (
                "In my past project, I architected a high-throughput microservices system with Kafka and Redis caching."
                if q_idx % 2 == 1 else "I just used a simple loop and print statements."
            )
            cross_q, fin = engine.process_candidate_turn(sample_answer)
            assert fin is False
            assert engine.state == "follow_up"
            assert engine.current_difficulty == expected_diff

            # Answer follow-up -> advances to next main question
            next_q, fin = engine.process_candidate_turn("We monitored latencies with Prometheus metrics.")
            assert engine.current_difficulty == expected_diff
            if q_idx < 6:
                assert fin is False
                assert engine.state == "main_question"
                recorded_questions.append((q_idx + 1, engine.current_difficulty, next_q))
            else:
                assert fin is True
                assert engine.state == "completed"

        # Verify all 6 main questions had the exact expected fixed difficulty
        assert len(recorded_questions) == 6
        for idx, diff, q_text in recorded_questions:
            assert diff == expected_diff, f"Mode {mode} question {idx} had difficulty {diff} instead of {expected_diff}"

def test_fallback_logging_when_level_has_too_few_questions(mock_settings, caplog):
    """
    TEST (2): Fallback logging when the level has too few questions.
    Requesting N=7 when bank only has 6 questions logs a warning and fills from nearest level.
    """
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        engine = InterviewEngine(
            session_id="test-fallback-exhausted",
            role="Software Developer",
            total_main_questions=7,
            difficulty_mode="easy",
            settings=mock_settings
        )
        assert len(engine.main_questions) == 7

        # Start interview and run through questions to verify fallback logging
        engine.start_interview()
        engine.process_candidate_turn("Candidate introduction.")
        for _ in range(6):
            engine.process_candidate_turn("Main answer with detailed technical solution.")
            engine.process_candidate_turn("Followup answer clarifying requirements.")

    # Check that fallback warning was logged
    warning_logged = any(
        "filling from nearest level" in record.message or "too few questions" in record.message or "exhausted" in record.message
        for record in caplog.records
    )
    assert warning_logged, f"Expected fallback warning log, got records: {[r.message for r in caplog.records]}"

def test_adaptive_snapshot(mock_settings):
    """
    TEST (3): Adaptive snapshot test.
    With scripted HIGH/MID/LOW bands, the question-level sequence equals the sequence
    recorded before changes (tests/fixtures/adaptive_sequence_snapshot.json).
    """
    snapshot_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "tests", "fixtures", "adaptive_sequence_snapshot.json"
    )
    assert os.path.exists(snapshot_path), f"Snapshot file missing at {snapshot_path}"
    with open(snapshot_path, "r", encoding="utf-8") as f:
        expected_snapshot = json.load(f)

    # Scripted band evaluations for turns 1 to 5:
    # Q1: HIGH -> transitions diff 2 -> 3
    # Q2: HIGH -> transitions diff 3 -> 3
    # Q3: LOW  -> transitions diff 3 -> 2
    # Q4: LOW  -> transitions diff 2 -> 1
    # Q5: MID  -> transitions diff 1 -> 1
    scripted_evals = [
        # Q1: High (relevance=5, depth=5 -> composite high)
        PerAnswerEvaluation(
            scores=ScoreBreakdown(relevance=5.0, depth_and_evidence=5.0, structure_and_clarity=5.0, professionalism=5.0),
            summary="Exceptional answer", model_used="qwen/qwen3.8-27b"
        ),
        # Q2: High
        PerAnswerEvaluation(
            scores=ScoreBreakdown(relevance=5.0, depth_and_evidence=5.0, structure_and_clarity=5.0, professionalism=5.0),
            summary="Exceptional answer", model_used="qwen/qwen3.8-27b"
        ),
        # Q3: Low (relevance=1, depth=1 -> composite low)
        PerAnswerEvaluation(
            scores=ScoreBreakdown(relevance=1.0, depth_and_evidence=1.0, structure_and_clarity=1.0, professionalism=1.0),
            summary="Weak answer", model_used="qwen/qwen3.8-27b"
        ),
        # Q4: Low
        PerAnswerEvaluation(
            scores=ScoreBreakdown(relevance=1.0, depth_and_evidence=1.0, structure_and_clarity=1.0, professionalism=1.0),
            summary="Weak answer", model_used="qwen/qwen3.8-27b"
        ),
        # Q5: Mid (relevance=3, depth=3 -> composite mid)
        PerAnswerEvaluation(
            scores=ScoreBreakdown(relevance=3.0, depth_and_evidence=3.0, structure_and_clarity=3.0, professionalism=3.0),
            summary="Average answer", model_used="qwen/qwen3.8-27b"
        )
    ]

    engine = InterviewEngine(
        session_id="test-adaptive-replay",
        role="Software Developer",
        level="1-3 years",
        language="en",
        total_main_questions=6,
        difficulty_mode="adaptive",
        settings=mock_settings
    )

    actual_sequence = []

    # Warm-up
    engine.start_interview()
    q1_text, _ = engine.process_candidate_turn("Hello, I am a software engineer.")
    actual_sequence.append({
        "idx": 1,
        "difficulty": engine.current_difficulty,
        "question": q1_text
    })

    for q_idx in range(1, 6):
        # Mock the main evaluation future with the scripted evaluation
        mock_eval = scripted_evals[q_idx - 1]
        dummy_future = MagicMock()
        dummy_future.done.return_value = True
        dummy_future.result.return_value = mock_eval

        # Candidate answers main question -> triggers follow up
        engine.process_candidate_turn("Main candidate response here.")
        # Inject mocked main eval future before follow up transition
        engine._main_eval_future = dummy_future

        # Candidate answers follow-up -> advances to next main question
        next_q, is_done = engine.process_candidate_turn("Follow-up response here.")
        if q_idx < 6:
            actual_sequence.append({
                "idx": q_idx + 1,
                "difficulty": engine.current_difficulty,
                "question": next_q
            })

    assert len(actual_sequence) == len(expected_snapshot) == 6
    for act, exp in zip(actual_sequence, expected_snapshot):
        assert act["idx"] == exp["idx"]
        assert act["difficulty"] == exp["difficulty"]
        assert act["question"] == exp["question"]

def test_invalid_difficulty_validation():
    """
    TEST (4): Invalid difficulty value => 400 (REST) and error event (WS).
    """
    # 1. REST endpoint validation
    client = TestClient(app)
    res = client.post("/api/session/start", json={
        "role": "Software Developer",
        "level": "1-3 years",
        "consent": True,
        "difficulty": "super_hard"
    })
    assert res.status_code == 400
    assert "Invalid difficulty mode" in res.json().get("detail", "")

    # Valid REST requests succeed
    res_valid = client.post("/api/session/start", json={
        "role": "Software Developer",
        "level": "1-3 years",
        "consent": True,
        "difficulty": "easy"
    })
    assert res_valid.status_code == 200
    assert res_valid.json().get("difficulty") == "easy"

    # 2. Engine raises ValueError directly on invalid difficulty
    with pytest.raises(ValueError, match="Invalid difficulty mode"):
        InterviewEngine(
            session_id="test-invalid",
            role="Software Developer",
            difficulty_mode="impossible_level"
        )

def test_report_header_and_adaptation_text_suppression():
    """
    TEST (5): Report header text and adaptation text suppression.
    - Header shows "Difficulty mode: Easy|Medium|Hard|Adaptive".
    - For fixed modes, any text talking about difficulty adaptation is suppressed.
    """
    dummy_report = EvaluationReport(
        scores=ScoreBreakdown(
            relevance=4.0,
            depth_and_evidence=4.0,
            structure_and_clarity=4.0,
            professionalism=4.0,
            overall=80.0
        ),
        scores_10={
            "relevance": 8.0,
            "depth_and_evidence": 8.0,
            "structure_and_clarity": 8.0,
            "professionalism": 8.0
        },
        coverage_summary="Score based on 4 candidate answers",
        difficulty_mode="easy",
        calculation_explanation="Question score = mean(4 dimensions). Note: Live difficulty band is driven by the light per-answer score on the main answer alone, whereas the report table displays the composite exchange evaluation."
    )

    # 1. Fixed mode: Easy
    md_easy = format_session_markdown(
        session_id="test-easy-rep",
        role="Software Developer",
        level="fresher",
        language="English",
        report=dummy_report,
        difficulty_mode="easy"
    )

    assert "**Difficulty mode:** Easy" in md_easy
    assert "Live difficulty band" not in md_easy
    assert "difficulty adaptation" not in md_easy.lower()

    # 2. Fixed mode: Hard
    dummy_report_hard = EvaluationReport(
        scores=ScoreBreakdown(overall=90.0),
        difficulty_mode="hard",
        calculation_explanation="Question score = mean(4 dimensions). Difficulty adaptation is disabled."
    )
    md_hard = format_session_markdown(
        session_id="test-hard-rep",
        role="Software Developer",
        level="senior",
        language="English",
        report=dummy_report_hard,
        difficulty_mode="hard"
    )
    assert "**Difficulty mode:** Hard" in md_hard
    assert "difficulty adaptation" not in md_hard.lower()

    # 3. Adaptive mode
    dummy_report_adaptive = EvaluationReport(
        scores=ScoreBreakdown(
            relevance=4.0,
            depth_and_evidence=4.0,
            structure_and_clarity=4.0,
            professionalism=4.0,
            overall=75.0
        ),
        scores_10={
            "relevance": 7.5,
            "depth_and_evidence": 7.5,
            "structure_and_clarity": 7.5,
            "professionalism": 7.5
        },
        coverage_summary="Score based on 4 candidate answers",
        difficulty_mode="adaptive"
    )
    turns_sum = [
        {"turn_order": 1, "status": "Scored", "score_10": 7.5, "dimensions": {"relevance": 7.5, "depth_and_evidence": 7.5, "structure_and_clarity": 7.5, "professionalism": 7.5}, "answer": "Valid ans"}
    ]
    fin_rep = _finalize_evaluation_report(dummy_report_adaptive, turns_sum, "Software Developer", 1)
    md_adaptive = format_session_markdown(
        session_id="test-adaptive-rep",
        role="Software Developer",
        level="1-3 years",
        language="English",
        report=fin_rep,
        difficulty_mode="adaptive"
    )
    assert "**Difficulty mode:** Adaptive" in md_adaptive
    assert "Note: Live difficulty band is driven by the light per-answer score" in md_adaptive

@pytest.mark.e2e
def test_playwright_difficulty_chips():
    """
    TEST (6): Playwright test with fake providers:
    chips visible, selection sent in the start message, default Adaptive.
    """
    import subprocess
    script_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "frontend", "scripts", "test_difficulty_chips_playwright.cjs"
    )
    result = subprocess.run(
        ["node", script_path],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60
    )
    assert result.returncode == 0, f"Playwright test failed:\n{result.stderr}\n{result.stdout}"
    assert "ALL PLAYWRIGHT DIFFICULTY CHIP TESTS PASSED (PASS)" in result.stdout

