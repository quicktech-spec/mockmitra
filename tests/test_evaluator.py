import json
import pytest
from unittest.mock import MagicMock
from backend.config import Settings
from backend.interview.evaluator import (
    InterviewEvaluator,
    EvaluationReport,
    ScoreBreakdown,
    classify_turn,
    build_safe_fallback_report
)

@pytest.fixture
def mock_settings():
    return Settings(
        groq_api_key="mock-key-dummy",
        evaluation_model="openai/gpt-oss-120b"
    )

SAMPLE_VALID_JSON = json.dumps({
    "scores": {
        "relevance": 4.2,
        "depth_and_evidence": 3.8,
        "structure_and_clarity": 4.0,
        "professionalism": 4.0,
        "overall": 80.0
    },
    "strengths": [
        "Clear and structured articulation of ideas",
        "Demonstrated strong problem-solving mindset",
        "Good understanding of backend engineering fundamentals"
    ],
    "improvements": [
        "Include more concrete quantitative metrics in examples",
        "Elaborate more on error handling strategies",
        "Speak more slowly when discussing complex distributed systems"
    ],
    "weakest_question": "Tell me about a challenging bug you encountered in your code.",
    "candidate_original_answer": "I just checked the logs and fixed it.",
    "rewritten_better_answer": "In my previous project, we observed a sudden latency spike in our payment service. I isolated the issue by analyzing distributed traces, discovered an unindexed database query causing table locks, applied an index, and reduced p99 latency by 70%.",
    "language_coaching": [
        "Try using 'spearheaded' instead of 'led' to emphasize leadership."
    ]
})

def test_classify_turn_rules():
    # 1. Short valid answer
    assert classify_turn("Yes, two years.") == "scorable"
    # 2. Fully in Hindi (Devanagari)
    assert classify_turn("हाँ, मुझे दो साल का अनुभव है।") == "scorable"
    # 3. In Hinglish
    assert classify_turn("Haan, mera two years ka experience hai.") == "scorable"
    # 4. English with a few grammar mistakes
    assert classify_turn("I having two year experience.") == "scorable"

    # Noise / Garbled cases:
    assert classify_turn("???!!!!") == "garbled"
    assert classify_turn("!@#$%^&*()") == "garbled"
    assert classify_turn("zzzzzzzzz") == "garbled"
    assert classify_turn("aaaaaaaaa") == "garbled"

    # Silent / Skipped cases:
    assert classify_turn("") == "silent"
    assert classify_turn("[No Speech Detected]") == "silent"
    assert classify_turn("skip") == "skipped"
    assert classify_turn("I would like to skip") == "skipped"

def test_safe_default_fills_none_scores_not_made_up_numbers():
    report = build_safe_fallback_report(
        data={"strengths": ["Clear voice"]},
        is_partial=True,
        missing_fields=["scores.depth_and_evidence"],
        unscored_count=2,
        scored_count=2
    )

    # Scores must be None (empty / "not scored"), NEVER made-up numbers!
    assert report.scores.relevance is None
    assert report.scores.depth_and_evidence is None
    assert report.scores.structure_and_clarity is None
    assert report.scores.professionalism is None
    assert report.scores.overall is None

    # Missing parts must be explicitly listed
    assert "scores.relevance" in report.missing_parts
    assert "scores.depth_and_evidence" in report.missing_parts

    # Coverage summary must state exactly what it is based on
    assert "based on 2 of 4 candidate answers (2 unscored)" in report.coverage_summary

def test_evaluator_valid_json(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=SAMPLE_VALID_JSON))]
    evaluator.groq_client.chat.completions.create.return_value = mock_resp

    history = [
        {"speaker": "interviewer", "text": "Introduce yourself."},
        {"speaker": "candidate", "text": "I am a backend engineer."}
    ]

    report = evaluator.evaluate("session-123", "Software Developer", "fresher", "en", history)

    assert isinstance(report, EvaluationReport)
    assert report.scores.overall == 80.0
    assert report.scores.relevance == 4.2
    assert report.scores.depth_and_evidence == 3.8
    assert len(report.strengths) == 3
    assert len(report.improvements) == 3
    assert report.is_partial is False
    assert evaluator.groq_client.chat.completions.create.call_count == 1

def test_evaluator_invalid_json_then_valid_retry(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    # Attempt 1: Invalid/malformed JSON
    bad_resp = MagicMock()
    bad_resp.choices = [MagicMock(message=MagicMock(content="Invalid JSON output without structure"))]

    # Attempt 2: Valid JSON
    good_resp = MagicMock()
    good_resp.choices = [MagicMock(message=MagicMock(content=SAMPLE_VALID_JSON))]

    evaluator.groq_client.chat.completions.create.side_effect = [bad_resp, good_resp]

    history = [{"speaker": "candidate", "text": "My answer here is detailed and complete."}]
    report = evaluator.evaluate("session-124", "Sales Executive", "1-3 years", "en", history)

    assert isinstance(report, EvaluationReport)
    assert evaluator.groq_client.chat.completions.create.call_count == 2
    assert report.scores.relevance == 4.2

def test_evaluator_falls_back_to_safe_partial_without_crashing(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    # Model returns malformed JSON on both attempts
    bad_resp = MagicMock()
    bad_resp.choices = [MagicMock(message=MagicMock(content="Malformed JSON still"))]
    evaluator.groq_client.chat.completions.create.return_value = bad_resp

    history = [{"speaker": "candidate", "text": "My detailed answer is here."}]

    report = evaluator.evaluate("session-125", "Sales Executive", "senior", "en", history)

    assert isinstance(report, EvaluationReport)
    assert report.is_partial is True
    assert report.status == "partial"
    assert len(report.missing_parts) > 0
    # Missing scores must be None, not made up
    assert report.scores.relevance is None
    assert evaluator.groq_client.chat.completions.create.call_count == 2

def test_evaluator_all_answers_skipped(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    history = [
        {"speaker": "interviewer", "text": "What is REST?"},
        {"speaker": "candidate", "text": "skip"},
        {"speaker": "interviewer", "text": "What is SQL?"},
        {"speaker": "candidate", "text": "I want to skip this question."},
        {"speaker": "interviewer", "text": "What is Docker?"},
        {"speaker": "candidate", "text": "pass"}
    ]

    report = evaluator.evaluate("session-all-skipped", "Software Developer", "fresher", "en", history)

    assert isinstance(report, EvaluationReport)
    assert report.is_partial is True
    assert report.scored_turns_count == 0
    assert report.unscored_turns_count == 3
    assert report.scores.relevance is None
    assert "Score based on 0 of 3 candidate answers (3 unscored)" in report.coverage_summary
    assert evaluator.groq_client.chat.completions.create.call_count == 0

def test_evaluator_half_answers_skipped(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=SAMPLE_VALID_JSON))]
    evaluator.groq_client.chat.completions.create.return_value = mock_resp

    history = [
        {"speaker": "interviewer", "text": "Question 1?"},
        {"speaker": "candidate", "text": "I designed microservices using FastAPI and PostgreSQL."},
        {"speaker": "interviewer", "text": "Question 2?"},
        {"speaker": "candidate", "text": "skip"},
        {"speaker": "interviewer", "text": "Question 3?"},
        {"speaker": "candidate", "text": "We optimized slow queries using composite B-tree indexes."},
        {"speaker": "interviewer", "text": "Question 4?"},
        {"speaker": "candidate", "text": "pass"}
    ]

    report = evaluator.evaluate("session-half-skipped", "Software Developer", "1-3 years", "en", history)

    assert isinstance(report, EvaluationReport)
    assert report.scored_turns_count == 2
    assert report.unscored_turns_count == 2
    assert "Score based on 2 of 4 candidate answers (2 unscored)" in report.coverage_summary
    assert evaluator.groq_client.chat.completions.create.call_count == 1

def test_evaluator_empty_text(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    history = [
        {"speaker": "interviewer", "text": "Question 1?"},
        {"speaker": "candidate", "text": ""},
        {"speaker": "interviewer", "text": "Question 2?"},
        {"speaker": "candidate", "text": "[No Speech Detected]"},
        {"speaker": "interviewer", "text": "Question 3?"},
        {"speaker": "candidate", "text": "..."}
    ]

    report = evaluator.evaluate("session-empty-text", "Software Developer", "fresher", "en", history)

    assert isinstance(report, EvaluationReport)
    assert report.is_partial is True
    assert report.scored_turns_count == 0
    assert report.unscored_turns_count == 3
    assert report.scores.relevance is None
    assert evaluator.groq_client.chat.completions.create.call_count == 0

def test_evaluator_one_very_long_answer(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=SAMPLE_VALID_JSON))]
    evaluator.groq_client.chat.completions.create.return_value = mock_resp

    long_answer = (
        "In our enterprise architectural transformation initiative, we spearheaded the complete migration from a monolithic legacy system to an event-driven microservices architecture hosted on Kubernetes. "
        "We decomposed the core domain into discrete bounded contexts including billing, inventory, user management, and real-time notification dispatch. "
        "For database isolation, each microservice maintained dedicated PostgreSQL instances with asynchronous replication. "
        "To address distributed transactions across microservices, we implemented the Saga pattern with compensating transactions coordinated through Apache Kafka message buses with strictly ordered partition keys. "
        "During high-load flash events where concurrency peaked at over one hundred thousand requests per second, we utilized Redis for distributed locking and token bucket rate limiting. "
        "We also integrated OpenTelemetry for distributed tracing across service meshes with Envoy proxy sidecars. "
        "This architectural redesign reduced our p99 query latency from four seconds to thirty-two milliseconds, eliminated database deadlocks entirely, and enabled four autonomous squads to deploy independently multiple times a day with zero recorded downtime. "
    ) * 4 # over 600 words

    history = [
        {"speaker": "interviewer", "text": "Describe a major system migration you led."},
        {"speaker": "candidate", "text": long_answer}
    ]

    report = evaluator.evaluate("session-long-answer", "Software Developer", "senior", "en", history)

    assert isinstance(report, EvaluationReport)
    assert report.scored_turns_count == 1
    assert report.unscored_turns_count == 0
    assert evaluator.groq_client.chat.completions.create.call_count == 1

def test_evidence_verification_exact_and_fabricated_quotes():
    from backend.interview.evaluator import verify_report_evidence, verify_evidence_snippet, parse_and_validate_json

    candidate_turns = [
        "I built the backend using FastAPI and PostgreSQL, and we handled around 500 requests per second."
    ]

    # Substring / normalized match tests
    assert verify_evidence_snippet(candidate_turns[0], "FastAPI and PostgreSQL") is True
    assert verify_evidence_snippet(candidate_turns[0], "fastapi and postgresql") is True
    assert verify_evidence_snippet(candidate_turns[0], "handled around 500 requests") is True
    assert verify_evidence_snippet(candidate_turns[0], "completely fabricated Kafka cluster") is False

    # EvaluationReport verification
    raw_json = json.dumps({
        "scores": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0, "overall": 80.0},
        "strengths": ["Demonstrated knowledge when mentioning 'FastAPI and PostgreSQL'"],
        "improvements": ["Did not mention 'Kubernetes auto-scaling groups'"],
        "weakest_question": "What architecture did you use?",
        "candidate_original_answer": "I built the backend using Kafka and Kubernetes clusters",
        "rewritten_better_answer": "Better answer here"
    })
    report = parse_and_validate_json(raw_json)
    verified_report = verify_report_evidence(report, candidate_turns)

    # Legitimate quote preserved
    assert "[evidence unverified]" not in verified_report.strengths[0]
    # Fabricated original answer flagged
    assert "[evidence unverified]" in verified_report.candidate_original_answer
    # Fabricated improvement quote flagged
    assert "[evidence unverified]" in verified_report.improvements[0]

def test_strengths_empty_is_valid():
    from backend.interview.evaluator import parse_and_validate_json

    raw_json = json.dumps({
        "scores": {"relevance": 3.0, "depth_and_evidence": 2.0, "structure_and_clarity": 3.0, "professionalism": 3.0, "overall": 55.0},
        "strengths": [], # 0 strengths is valid for brief answers
        "improvements": ["Needs to provide concrete metrics"],
        "weakest_question": "What is Python?",
        "candidate_original_answer": "It is a programming language.",
        "rewritten_better_answer": "Better answer"
    })
    report = parse_and_validate_json(raw_json)
    assert report.strengths == []
    assert "strengths" not in report.missing_parts
    assert report.is_partial is False

def test_evaluator_missing_field_retried_successfully(mock_settings):
    evaluator = InterviewEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    # Initial JSON missing "improvements"
    partial_json = json.dumps({
        "scores": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0, "overall": 80.0},
        "strengths": ["Good clarity"],
        "weakest_question": "Tell me about SQL",
        "candidate_original_answer": "I used Postgres.",
        "rewritten_better_answer": "Better answer"
    })
    # Field retry returns improvements
    field_retry_json = json.dumps({
        "improvements": ["Add quantitative latency numbers"]
    })

    main_resp = MagicMock()
    main_resp.choices = [MagicMock(message=MagicMock(content=partial_json))]
    retry_resp = MagicMock()
    retry_resp.choices = [MagicMock(message=MagicMock(content=field_retry_json))]

    evaluator.groq_client.chat.completions.create.side_effect = [main_resp, retry_resp]

    history = [{"speaker": "candidate", "text": "I used Postgres in my previous company."}]
    report = evaluator.evaluate("session-retry-field", "Software Developer", "fresher", "en", history)

    assert report.is_partial is False
    assert report.status == "completed"
    assert len(report.improvements) == 1
    assert "Add quantitative latency numbers" in report.improvements[0]
    assert evaluator.groq_client.chat.completions.create.call_count == 2

def test_per_answer_evaluator_fast(mock_settings):
    from backend.interview.evaluator import PerAnswerEvaluator, PerAnswerEvaluation

    evaluator = PerAnswerEvaluator(settings=mock_settings)
    evaluator._groq_client = MagicMock()

    mock_resp = MagicMock()
    mock_resp.choices = [MagicMock(message=MagicMock(content=json.dumps({
        "scores": {
            "relevance": 4.5,
            "depth_and_evidence": 4.0,
            "structure_and_clarity": 4.5,
            "professionalism": 4.5,
            "overall": 8.8
        },
        "evidence": {
            "relevance": "FastAPI and PostgreSQL",
            "depth_and_evidence": "500 requests per second",
            "structure_and_clarity": "I built the backend",
            "professionalism": "handled"
        }
    })))]
    evaluator.groq_client.chat.completions.create.return_value = mock_resp

    answer = "I built the backend using FastAPI and PostgreSQL, and we handled around 500 requests per second."
    eval_res = evaluator.evaluate_answer("Software Developer", "1-3 years", "Describe your tech stack.", answer)

    assert isinstance(eval_res, PerAnswerEvaluation)
    assert eval_res.scores.relevance == 4.5
    assert eval_res.scores.depth_and_evidence == 4.0
    assert eval_res.evidence["depth_and_evidence"] == "500 requests per second"
    assert "[evidence unverified]" not in eval_res.evidence["depth_and_evidence"]
    assert eval_res.latency_s >= 0.0
