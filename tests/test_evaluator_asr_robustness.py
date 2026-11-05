import pytest
from backend.interview.evaluator import preprocess_for_evaluation, EvaluationReport, ScoreBreakdown, verify_report_evidence, _finalize_evaluation_report
from backend.interview.prompts import LIGHT_PER_ANSWER_SYSTEM_PROMPT, EVALUATION_SYSTEM_PROMPT

def test_fillers_removed_pure():
    """Verifies that pure filler tokens (uh, um, umm, er, erm, hmm, ah) are removed."""
    raw = "Uh, basically I use EXPLAIN ANALYZE, um, on a staging replica. Hmm, then er, I add an index."
    cleaned = preprocess_for_evaluation(raw)
    for filler in ["uh", "um", "hmm", "er"]:
        assert filler not in cleaned.lower().split()
    assert "EXPLAIN ANALYZE" in cleaned
    assert "staging replica" in cleaned
    assert "add an index" in cleaned

def test_you_know_removed_when_set_off_by_commas_or_pauses():
    """Verifies that 'you know' is removed when set off by commas or pauses."""
    raw = "Threads are, you know, lightweight units of execution, you know. But on the other hand, it works."
    cleaned = preprocess_for_evaluation(raw)
    assert "you know" not in cleaned.lower()
    assert "lightweight units of execution" in cleaned

def test_real_words_like_and_you_know_preserved():
    """
    Verifies that 'like' is preserved (never removed as filler),
    and 'you know' used as real content/words is preserved.
    """
    # 'like' as verb / preposition / content
    raw_like = "A process is like an independent program and I like Python."
    cleaned_like = preprocess_for_evaluation(raw_like)
    assert "like an independent program" in cleaned_like
    assert "like Python" in cleaned_like

    # 'you know' as genuine question / content
    raw_yk1 = "Do you know how to configure PostgreSQL replication?"
    cleaned_yk1 = preprocess_for_evaluation(raw_yk1)
    assert "Do you know how to configure" in cleaned_yk1

    raw_yk2 = "As you know, our production servers had an outage yesterday."
    cleaned_yk2 = preprocess_for_evaluation(raw_yk2)
    assert "As you know" in cleaned_yk2

def test_original_transcript_untouched_in_report():
    """
    Verifies that pre-processing is only applied during evaluation input,
    and the candidate's original spoken transcript remains completely untouched in the report.
    """
    original_raw = "Uh, you know, I escalated the ticket to engineering and, like, it got fixed."
    turns_summary = [
        {
            "question_number": 1,
            "question": "What happened?",
            "question_text": "What happened?",
            "answer": original_raw,
            "evidence_quote": original_raw,
            "status": "Scored",
            "score": 5.0,
            "score_10": 5.0,
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 5.0, "structure_and_clarity": 5.0, "professionalism": 5.0}
        }
    ]
    report = EvaluationReport(
        scores=ScoreBreakdown(overall=50.0),
        strengths=["Good response."],
        improvements=["Add more detail."],
        turns_summary=turns_summary
    )
    report = verify_report_evidence(report, [original_raw])
    report = _finalize_evaluation_report(report, report.turns_summary, "Customer Support", scored_turns_count=1)

    # In the finalized turns_summary, answer text must be the exact original text
    assert report.turns_summary[0]["answer"] == original_raw
    assert "Uh, you know" in report.turns_summary[0]["answer"]

def test_prompts_include_asr_spoken_language_rule():
    """Verifies that both light per-answer and composite evaluator prompts include the new ASR rule."""
    expected_rule = "transcripts come from speech recognition, so phonetic or spelling errors, filler words and repetitions must not lower structure/professionalism/depth when the meaning is clear; judge content only"

    assert expected_rule.lower() in LIGHT_PER_ANSWER_SYSTEM_PROMPT.lower()
    assert expected_rule.lower() in EVALUATION_SYSTEM_PROMPT.lower()

def test_prompt_token_count_under_median_limit():
    """Verifies that the evaluator prompt stays well within the median <= 1,200 token budget."""
    # Words in LIGHT_PER_ANSWER_SYSTEM_PROMPT
    words = len(LIGHT_PER_ANSWER_SYSTEM_PROMPT.split())
    approx_tokens = int(words * 1.35)
    # Target: prompt alone is well under 1,000 tokens so total turn input (prompt + answer + question) is <= 1,200
    assert approx_tokens < 1000
    assert words < 750
