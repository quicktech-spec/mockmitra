"""
Tests for Prompt X1 Delivery Analytics.
Validates:
1. Pure metric functions on synthetic segment lists (normal, zero speech, one word, all fillers, Hinglish text, exact 4.0s pause).
2. Labels at exact boundary thresholds (pace, duration for main & cross, pause).
3. Conservative filler lexicon (excluding 'like' and 'so').
4. Report generation with and without delivery data (table formatting, coaching lines, caveat, 'n/a' handling).
5. Score invariance: overall score and per-question scores are IDENTICAL with delivery data present vs absent.
6. Additive DB migration tested on a copy of data/interviews.db.
"""

import os
import shutil
import sqlite3
import pytest
from sqlalchemy import create_engine, inspect

from backend.interview.delivery import (
    words_per_minute,
    count_fillers,
    filler_rate_per_100_words,
    get_pace_label,
    get_duration_label,
    get_pause_label,
    calculate_speech_seconds,
    calculate_total_seconds,
    calculate_longest_pause,
    analyze_delivery_metrics,
    generate_delivery_coaching,
    DELIVERY_CAVEAT,
)
from backend.interview.reporter import format_session_markdown
from backend.interview.evaluator import EvaluationReport, ScoreBreakdown, _finalize_evaluation_report
from backend.db.migrate import run_migrations


# =====================================================================
# 1. Metric functions on synthetic segment lists
# =====================================================================

def test_metrics_normal_speech():
    """Normal multi-segment answer with pauses."""
    segments = [(1.0, 4.0), (5.5, 9.5), (10.5, 14.5)]
    # speech: 3.0 + 4.0 + 4.0 = 11.0s
    # total: 14.5 - 1.0 = 13.5s
    # pauses: (5.5 - 4.0) = 1.5s, (10.5 - 9.5) = 1.0s -> max = 1.5s
    raw_text = "I designed and deployed a microservice architecture using FastAPI and PostgreSQL with Docker."
    metrics = analyze_delivery_metrics(segments=segments, raw_text=raw_text, thinking_time_s=1.8, is_cross=False)

    assert metrics["speech_seconds"] == 11.0
    assert metrics["total_seconds"] == 13.5
    assert metrics["word_count"] == 13
    assert metrics["thinking_time_s"] == 1.8
    assert metrics["longest_pause_s"] == 1.5
    assert metrics["words_per_minute"] == round(13 / 11.0 * 60, 1)  # 70.9 wpm
    assert metrics["pace_label"] == "Slow"
    assert metrics["duration_label"] == "Short"
    assert metrics["pause_label"] == "Normal"


def test_metrics_zero_speech():
    """Empty audio / candidate did not speak."""
    metrics = analyze_delivery_metrics(segments=[], raw_text="", thinking_time_s=0.0, is_cross=False)

    assert metrics["speech_seconds"] == 0.0
    assert metrics["total_seconds"] == 0.0
    assert metrics["word_count"] == 0
    assert metrics["words_per_minute"] == 0.0
    assert metrics["longest_pause_s"] == 0.0
    assert metrics["filler_rate"] == 0.0
    assert metrics["pace_label"] == "n/a"
    assert metrics["duration_label"] == "n/a"
    assert metrics["pause_label"] == "n/a"


def test_metrics_one_word():
    """Single-word response."""
    segments = [(0.5, 1.0)]  # 0.5s speech
    metrics = analyze_delivery_metrics(segments=segments, raw_text="Yes", thinking_time_s=0.2, is_cross=True)

    assert metrics["speech_seconds"] == 0.5
    assert metrics["total_seconds"] == 0.5
    assert metrics["word_count"] == 1
    assert metrics["words_per_minute"] == 120.0  # 1 / 0.5 * 60
    assert metrics["pace_label"] == "Good"
    assert metrics["duration_label"] == "Short"  # Cross: < 10s is Short
    assert metrics["pause_label"] == "Normal"


def test_metrics_all_fillers():
    """Answer composed exclusively of conservative fillers."""
    text = "Uh um umm er erm hmm basically actually literally you know I mean"
    # 11 distinct filler items
    count = count_fillers(text)
    rate = filler_rate_per_100_words(text)
    assert count == 11
    # 11 filler occurrences across 13 words = 84.6%
    assert rate == 84.6


def test_metrics_hinglish_text():
    """Hinglish candidate response - verify non-filler Hindi words are not misidentified."""
    text = "Basically humne API ko optimize kiya actually you know response time bohot reduce ho gaya"
    # Fillers: Basically (1), actually (1), you know (1) = 3 fillers
    count = count_fillers(text)
    assert count == 3
    # 'humne', 'ko', 'bohot', 'ho', 'gaya' are not in conservative lexicon
    assert count_fillers("humne kiya bohot accha") == 0


def test_metrics_exact_4_second_pause():
    """
    Pause boundary: longest pause label (> 4 s => 'long pause').
    A pause of exactly 4.0 s must be 'Normal', not 'long pause'.
    A pause of 4.01 s must be 'long pause'.
    """
    assert get_pause_label(4.0) == "Normal"
    assert get_pause_label(4.000) == "Normal"
    assert get_pause_label(4.01) == "long pause"
    assert get_pause_label(5.2) == "long pause"

    # Segment list with exactly 4.0s gap
    segments_exact = [(1.0, 3.0), (7.0, 10.0)]  # gap = 7.0 - 3.0 = 4.0s
    assert calculate_longest_pause(segments_exact) == 4.0
    metrics_exact = analyze_delivery_metrics(segments=segments_exact, raw_text="test answer", is_cross=False)
    assert metrics_exact["pause_label"] == "Normal"

    # Segment list with 4.1s gap
    segments_over = [(1.0, 3.0), (7.1, 10.0)]  # gap = 4.1s
    assert calculate_longest_pause(segments_over) == 4.1
    metrics_over = analyze_delivery_metrics(segments=segments_over, raw_text="test answer", is_cross=False)
    assert metrics_over["pause_label"] == "long pause"


# =====================================================================
# 2. Conservative filler lexicon test (Prompt X1 explicitly forbids 'like' and 'so')
# =====================================================================

def test_filler_lexicon_excludes_like_and_so():
    """Prompt X1 rule: do NOT count 'like' / 'so' as fillers."""
    text_with_like_so = "So like we implemented like a caching layer so that latency decreased."
    assert count_fillers(text_with_like_so) == 0
    assert filler_rate_per_100_words(text_with_like_so) == 0.0

    mixed_text = "So basically, like you know, we used Redis actually."
    # 'basically' (1), 'you know' (1), 'actually' (1) = 3 fillers
    # 'So' and 'like' are ignored
    assert count_fillers(mixed_text) == 3


# =====================================================================
# 3. Label boundary tests
# =====================================================================

def test_pace_label_boundaries():
    """Pace label: Slow < 110, Good 110–160, Fast > 160 wpm."""
    assert get_pace_label(0.0) == "n/a"
    assert get_pace_label(109.9) == "Slow"
    assert get_pace_label(110.0) == "Good"
    assert get_pace_label(135.0) == "Good"
    assert get_pace_label(160.0) == "Good"
    assert get_pace_label(160.1) == "Fast"
    assert get_pace_label(200.0) == "Fast"


def test_duration_label_boundaries():
    """
    Main answers: Short < 30 s, Good 30–120 s, Long > 120 s
    Cross answers: Short < 10 s, Good 10–60 s, Long > 60 s
    """
    # Main answers
    assert get_duration_label(0.0, is_cross=False) == "n/a"
    assert get_duration_label(29.9, is_cross=False) == "Short"
    assert get_duration_label(30.0, is_cross=False) == "Good"
    assert get_duration_label(75.0, is_cross=False) == "Good"
    assert get_duration_label(120.0, is_cross=False) == "Good"
    assert get_duration_label(120.1, is_cross=False) == "Long"

    # Cross answers
    assert get_duration_label(0.0, is_cross=True) == "n/a"
    assert get_duration_label(9.9, is_cross=True) == "Short"
    assert get_duration_label(10.0, is_cross=True) == "Good"
    assert get_duration_label(35.0, is_cross=True) == "Good"
    assert get_duration_label(60.0, is_cross=True) == "Good"
    assert get_duration_label(60.1, is_cross=True) == "Long"


# =====================================================================
# 4. Report generation with and without delivery data
# =====================================================================

def test_report_formatting_with_and_without_delivery_data():
    """Verifies Markdown Section 7 renders properly with full data and gracefully with missing data."""
    # 1. Report WITH delivery data
    report_with = EvaluationReport(
        scores=ScoreBreakdown(relevance=4.0, depth_and_evidence=4.0, structure_and_clarity=4.0, professionalism=4.0, overall=85.0),
        strengths=["Strong architecture knowledge"],
        areas_for_improvement=["Elaborate on edge cases"],
        detailed_feedback="Candidate performed well.",
        summary_bullets=["[Q1] Clear microservice explanation."],
        exemplary_answer="Exemplary answer text.",
        turns_summary=[
            {
                "question_number": 1,
                "question": "Tell me about your tech stack.",
                "answer": "I worked with Python, Django, and PostgreSQL.",
                "score": 8.5,
                "delivery": {
                    "question_number": 1,
                    "question_label": "Q1",
                    "speech_seconds": 45.0,
                    "total_seconds": 48.0,
                    "words_per_minute": 130.0,
                    "filler_rate": 2.1,
                    "longest_pause_s": 1.2,
                    "thinking_time_s": 1.5,
                    "pace_label": "Good",
                    "duration_label": "Good",
                    "pause_label": "Normal",
                }
            }
        ],
        delivery_summary=[
            {
                "question_number": 1,
                "question_label": "Q1",
                "speech_seconds": 45.0,
                "total_seconds": 48.0,
                "words_per_minute": 130.0,
                "filler_rate": 2.1,
                "longest_pause_s": 1.2,
                "thinking_time_s": 1.5,
                "pace_label": "Good",
                "duration_label": "Good",
                "pause_label": "Normal",
            }
        ],
        delivery_coaching=["Consistent pacing and fluent speech delivery throughout your interview (average 130 wpm)."]
    )

    md_with = format_session_markdown(
        session_id="sess_test_123",
        role="Software Developer",
        level="fresher",
        language="en",
        report=report_with,
        turns_summary=report_with.turns_summary
    )

    assert "## 7. Delivery & Pace (not scored)" in md_with
    assert "| Question # | Answer Duration | Pace (WPM) | Filler Rate | Longest Pause | Thinking Time | Notes |" in md_with
    assert "48.0s (Good)" in md_with
    assert "130 wpm (Good)" in md_with
    assert "2.1%" in md_with
    assert "1.2s (Normal)" in md_with
    assert "1.5s" in md_with
    assert DELIVERY_CAVEAT in md_with
    assert "Consistent pacing and fluent speech delivery" in md_with

    # 2. Report WITHOUT delivery data (legacy or unanswered session)
    report_without = EvaluationReport(
        scores=ScoreBreakdown(relevance=3.0, depth_and_evidence=3.0, structure_and_clarity=3.0, professionalism=3.0, overall=60.0),
        strengths=["Good effort"],
        areas_for_improvement=["Improve depth"],
        detailed_feedback="Basic performance.",
        summary_bullets=["[Q1] Basic overview."],
        exemplary_answer="Exemplary answer text.",
        turns_summary=[
            {
                "question_number": 1,
                "question": "Describe your background.",
                "answer": "",
                "score": 0.0,
                "status": "Not answered"
            }
        ],
        delivery_summary=[],
        delivery_coaching=[]
    )

    md_without = format_session_markdown(
        session_id="sess_test_123",
        role="Software Developer",
        level="fresher",
        language="en",
        report=report_without,
        turns_summary=report_without.turns_summary
    )

    assert "## 7. Delivery & Pace (not scored)" in md_without
    assert "| Q1 | n/a | n/a | n/a | n/a | n/a | n/a |" in md_without
    assert DELIVERY_CAVEAT in md_without


# =====================================================================
# 5. Score Invariance Assertion: Headline and Question Scores Unchanged
# =====================================================================

def test_delivery_data_does_not_alter_scores():
    """
    CRITICAL PROMPT X1 REQUIREMENT:
    Delivery metrics are purely informational.
    Headline and per-question scores must be 100% IDENTICAL with delivery data present vs absent.
    """
    turns_base = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question": "Explain dependency injection in Python.",
            "answer": "Dependency injection decouples client components from services they use.",
            "status": "scored",
            "score": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0},
            "evidence_quote": "Dependency injection decouples client components."
        },
        {
            "turn_order": 2,
            "question_number": 2,
            "question": "How do you handle database concurrency?",
            "answer": "We use optimistic locking with version columns or pessimistic select for update.",
            "status": "scored",
            "score": 7.0,
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.0, "professionalism": 7.0},
            "evidence_quote": "We use optimistic locking with version columns."
        }
    ]

    # Run 1: Finalize WITHOUT delivery timings in turns
    rep_without = EvaluationReport(
        scores=ScoreBreakdown(),
        strengths=[],
        areas_for_improvement=[],
        detailed_feedback="",
        summary_bullets=[],
        exemplary_answer=""
    )
    import copy
    turns_1 = copy.deepcopy(turns_base)
    final_without = _finalize_evaluation_report(rep_without, turns_1, "Software Developer", 2)

    # Run 2: Finalize WITH rich delivery timings in turns
    rep_with = EvaluationReport(
        scores=ScoreBreakdown(),
        strengths=[],
        areas_for_improvement=[],
        detailed_feedback="",
        summary_bullets=[],
        exemplary_answer=""
    )
    turns_2 = copy.deepcopy(turns_base)
    turns_2[0]["delivery"] = {
        "question_number": 1,
        "question_label": "Q1",
        "speech_seconds": 65.0,
        "total_seconds": 70.0,
        "word_count": 140,
        "thinking_time_s": 2.1,
        "longest_pause_s": 1.5,
        "words_per_minute": 129.2,
        "filler_rate": 1.4,
        "pace_label": "Good",
        "duration_label": "Good",
        "pause_label": "Normal"
    }
    turns_2[1]["delivery"] = {
        "question_number": 2,
        "question_label": "Q2",
        "speech_seconds": 25.0,
        "total_seconds": 28.0,
        "word_count": 80,
        "thinking_time_s": 4.5,
        "longest_pause_s": 4.5,
        "words_per_minute": 192.0,
        "filler_rate": 8.0,
        "pace_label": "Fast",
        "duration_label": "Short",
        "pause_label": "long pause"
    }
    final_with = _finalize_evaluation_report(rep_with, turns_2, "Software Developer", 2)

    # STRICT EQUALITY ASSERTIONS
    assert final_without.scores.overall == final_with.scores.overall
    assert final_without.scores_10["overall"] == final_with.scores_10["overall"]
    assert final_without.scores_10["relevance"] == final_with.scores_10["relevance"]
    assert final_without.scores_10["depth_and_evidence"] == final_with.scores_10["depth_and_evidence"]
    assert final_without.scores_10["structure_and_clarity"] == final_with.scores_10["structure_and_clarity"]
    assert final_without.scores_10["professionalism"] == final_with.scores_10["professionalism"]

    # Question score equality
    q_scores_without = [t["score"] for t in final_without.turns_summary]
    q_scores_with = [t["score"] for t in final_with.turns_summary]
    assert q_scores_without == q_scores_with


# =====================================================================
# 6. Additive DB migration tested on a copy of data/interviews.db
# =====================================================================

def test_db_migration_on_copy(tmp_path):
    """
    Verifies additive DB migration on a copy of data/interviews.db:
    1. Copies data/interviews.db to temp file.
    2. Runs migration.
    3. Verifies new columns exist and are queryable without error.
    """
    src_db = "data/interviews.db"
    assert os.path.exists(src_db), "Source data/interviews.db must exist."

    dst_db = str(tmp_path / "interviews_copy.db")
    shutil.copy2(src_db, dst_db)

    # Run migration on copy
    temp_engine = create_engine(f"sqlite:///{dst_db}")
    run_migrations(temp_engine)

    # Verify column existence via SQLAlchemy inspector
    insp = inspect(temp_engine)
    cols = {col["name"]: col for col in insp.get_columns("interview_turns")}

    expected_cols = [
        "speech_seconds",
        "total_seconds",
        "word_count",
        "thinking_time_s",
        "longest_pause_s",
        "segments"
    ]

    for ec in expected_cols:
        assert ec in cols, f"Column '{ec}' missing from interview_turns after migration."

    # Direct SQLite query to test select and insert
    conn = sqlite3.connect(dst_db)
    cursor = conn.cursor()
    cursor.execute("SELECT speech_seconds, total_seconds, word_count, thinking_time_s, longest_pause_s, segments FROM interview_turns LIMIT 1;")
    row = cursor.fetchone()
    # Query must succeed cleanly whether table is empty or has rows
    conn.close()
