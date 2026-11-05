"""
tests/test_never_speak_reasoning.py

Tests for Prompt R1B Task 1:
1. Never speak reasoning:
   - When a model returns empty content and non-empty reasoning, it is treated as a FAILURE.
   - Logged in call_logs with status='error' and error_message='empty content'.
   - Client immediately falls through to the next model in the routing list (no sleep > 1.0s).
   - Final returned content NEVER contains the reasoning string.
2. If all models return blank, caller receives a clean error and the interview engine
   uses its safe fallback line without leaking any reasoning text.
"""

import time
import pytest
from unittest.mock import MagicMock
from backend.config import Settings
from backend.llm.client import MultiProviderLLMClient, LLMResponse
from backend.llm.key_pool import KeyPool, KeySlot
from backend.db.database import SessionLocal, init_db
from backend.db.models import CallLog
from backend.interview.engine import InterviewEngine, DecisionOutput

@pytest.fixture
def clean_call_logs():
    init_db()
    db = SessionLocal()
    max_id = db.query(CallLog.id).order_by(CallLog.id.desc()).first()
    cutoff_id = max_id[0] if max_id else 0
    db.close()
    yield
    db = SessionLocal()
    try:
        db.query(CallLog).filter(CallLog.id > cutoff_id).delete()
        db.commit()
    finally:
        db.close()

def test_empty_content_with_reasoning_falls_through_to_next_model(clean_call_logs):
    """
    Fake gpt-oss response with content "" and reasoning "secret chain of thought":
    - Client must NOT use the reasoning as content.
    - Logs status=error, error="empty content".
    - Falls through immediately to the next model in routing.
    - Final text never contains the reasoning string.
    """
    settings = Settings(
        groq_api_key="fake_key",
        routing={
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"}
            ]
        }
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool)

    # Mock client: gpt-oss-20b returns empty content with secret reasoning
    # qwen/qwen3.8-27b returns valid content
    def mock_chat_create(model, *args, **kwargs):
        mock_resp = MagicMock()
        if model == "openai/gpt-oss-20b":
            msg = MagicMock(content="", reasoning="secret chain of thought: evaluate user depth")
            mock_resp.choices = [MagicMock(message=msg)]
            mock_resp.usage = MagicMock(prompt_tokens=50, completion_tokens=25, total_tokens=75)
            mock_resp.usage.completion_tokens_details = MagicMock(reasoning_tokens=25)
        else:
            msg = MagicMock(content="What specific metric did you use?", reasoning=None)
            mock_resp.choices = [MagicMock(message=msg)]
            mock_resp.usage = MagicMock(prompt_tokens=40, completion_tokens=15, total_tokens=55)
            mock_resp.usage.completion_tokens_details = MagicMock(reasoning_tokens=0)
        return mock_resp

    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.side_effect = mock_chat_create
    client._get_groq_client = lambda slot, key: mock_sdk

    t0 = time.perf_counter()
    resp = client.generate([{"role": "user", "content": "I improved system uptime."}], call_type="cross_question")
    elapsed = time.perf_counter() - t0

    # 1. Did not sleep > 1.0s
    assert elapsed < 1.0, f"Took too long to fall through: {elapsed:.2f}s"

    # 2. Answered by the fallback model
    assert resp.model == "qwen/qwen3.8-27b"
    assert resp.content == "What specific metric did you use?"

    # 3. Reasoning text NEVER appears in the output
    assert "secret chain of thought" not in resp.content
    assert "evaluate user depth" not in resp.content

    # 4. Check call_logs: gpt-oss-20b was logged with error='empty content'
    db = SessionLocal()
    try:
        err_log = db.query(CallLog).filter(
            CallLog.model == "openai/gpt-oss-20b",
            CallLog.status == "error"
        ).order_by(CallLog.id.desc()).first()
        assert err_log is not None, "Expected error log for empty content"
        assert "empty content" in err_log.error_message.lower()
    finally:
        db.close()

def test_all_models_blank_content_engine_safe_fallback(clean_call_logs):
    """
    If all models return blank content (with reasoning):
    - Client raises clean RuntimeError without reasoning text.
    - Engine catches exception and uses its safe fallback line.
    - No reasoning text is ever spoken or persisted.
    """
    settings = Settings(
        groq_api_key="fake_key",
        routing={
            "cross_question": [
                {"provider": "groq", "model": "openai/gpt-oss-20b"},
                {"provider": "groq", "model": "qwen/qwen3.8-27b"}
            ]
        }
    )
    pool = KeyPool("groq", slots=[KeySlot("groq#1", "fake_key")])
    client = MultiProviderLLMClient(settings=settings, groq_pool=pool)

    # All models return empty content
    def mock_all_empty(model, *args, **kwargs):
        mock_resp = MagicMock()
        msg = MagicMock(content="", reasoning="highly confidential internal deliberation")
        mock_resp.choices = [MagicMock(message=msg)]
        mock_resp.usage = MagicMock(prompt_tokens=30, completion_tokens=20, total_tokens=50)
        mock_resp.usage.completion_tokens_details = MagicMock(reasoning_tokens=20)
        return mock_resp

    mock_sdk = MagicMock()
    mock_sdk.chat.completions.create.side_effect = mock_all_empty
    client._get_groq_client = lambda slot, key: mock_sdk

    # 1. Direct client call raises RuntimeError without reasoning text
    with pytest.raises(RuntimeError) as exc_info:
        client.generate([{"role": "user", "content": "test"}], call_type="cross_question")
    assert "highly confidential" not in str(exc_info.value)
    assert "All LLM providers in fallback chain failed" in str(exc_info.value)

    # 2. Engine integration: engine catches failure and uses safe fallback question
    engine = InterviewEngine(session_id="test_safe_fallback_sess", settings=settings)
    engine.llm_client = client
    engine.last_interviewer_question = "How do you handle customer escalations?"

    fu_question = engine._generate_adaptive_followup(
        candidate_input="I listened actively and checked logs to resolve the issue.",
        decision=DecisionOutput(
            score_10=5.0, score_100=50.0, band="MID", action="push_deeper",
            current_difficulty=2, followup_count=1, should_followup=True, reason="Push deeper"
        )
    )

    # Engine used safe fallback question
    assert "Could you walk me through the specific steps and measurable outcome" in fu_question
    # Reasoning text never leaked to engine or TTS string
    assert "confidential" not in fu_question
    assert "deliberation" not in fu_question
