import pytest
from unittest.mock import patch, MagicMock
from backend.config import Settings
from backend.llm.client import MultiProviderLLMClient

@pytest.fixture
def mock_settings():
    return Settings(
        groq_api_key="mock-groq-key-never-real",
        gemini_api_key="mock-gemini-key-never-real",
        live_chat_model="qwen/qwen3.8-27b",
        fallback_chat_model="openai/gpt-oss-20b",
        gemini_fallback_model="gemini-3.8-flash"
    )

def test_fallback_chain_primary_fails_second_fails_third_answers(mock_settings):
    client = MultiProviderLLMClient(settings=mock_settings)
    messages = [{"role": "user", "content": "Hello"}]

    # Simulate: Primary fails (e.g. rate limit), Second fails (e.g. timeout), Third (Gemini) answers
    with patch.object(client, "_call_groq") as mock_groq, \
         patch.object(client, "_call_gemini") as mock_gemini:

        # Groq primary fails with RateLimitError, fallback fails with TimeoutError
        mock_groq.side_effect = [
            Exception("Rate limit reached (429)"),
            Exception("Request timed out (504)")
        ]
        
        # Gemini answers successfully
        mock_gemini.return_value = "<think>Gemini thought</think>Hello from Gemini fallback!"

        response = client.generate(messages)

        # Verify calls
        assert mock_groq.call_count == 2
        mock_gemini.assert_called_once()

        # Verify response attributes
        assert response.provider == "Google Gemini"
        assert response.model == "gemini-3.8-flash"
        assert response.content == "Hello from Gemini fallback!"
        assert response.latency_ms >= 0

def test_fallback_chain_primary_succeeds(mock_settings):
    client = MultiProviderLLMClient(settings=mock_settings)
    messages = [{"role": "user", "content": "Hello"}]

    with patch.object(client, "_call_groq") as mock_groq, \
         patch.object(client, "_call_gemini") as mock_gemini:

        mock_groq.return_value = "Hello from primary Groq!"

        response = client.generate(messages)

        assert mock_groq.call_count == 1
        mock_gemini.assert_not_called()
        assert response.provider == "Groq"
        assert response.model == "qwen/qwen3.8-27b"
        assert response.content == "Hello from primary Groq!"

def test_fallback_chain_all_fail_raises_runtime_error(mock_settings):
    client = MultiProviderLLMClient(settings=mock_settings)
    messages = [{"role": "user", "content": "Hello"}]

    with patch.object(client, "_call_groq") as mock_groq, \
         patch.object(client, "_call_gemini") as mock_gemini:

        mock_groq.side_effect = Exception("Groq unavailable")
        mock_gemini.side_effect = Exception("Gemini unavailable")

        with pytest.raises(RuntimeError) as exc_info:
            client.generate(messages)

        assert "All LLM providers in fallback chain failed" in str(exc_info.value)


def test_simulated_429_long_retry_does_not_delay_live_call_more_than_two_seconds(mock_settings):
    """
    Prompt 8E Requirement 2:
    Simulates a primary Groq 429 error with 'retry in 1m30s' (90s wait).
    In the live interview path (allow_long_backoff=False, default):
    - Client must NOT sleep for 90s.
    - Total elapsed latency must be well under 2.0s.
    - Call falls back immediately to secondary provider.
    """
    import time
    from backend.llm.client import MultiProviderLLMClient, parse_retry_after

    # 1. Verify parser parses 1m30s to 90.0 seconds
    parsed_s = parse_retry_after("Rate limit reached: Please try again in 1m30s.")
    assert parsed_s == 90.0

    client = MultiProviderLLMClient(settings=mock_settings, allow_long_backoff=False, max_backoff_s=2.0)
    messages = [{"role": "user", "content": "What is Python?"}]

    # Groq primary raises 429 with 1m30s retry demand
    def mock_primary_call(model, *args, **kwargs):
        if model == mock_settings.live_chat_model:
            raise Exception("Rate limit reached for model `qwen/qwen3.8-27b`. Please try again in 1m30s.")
        return "Response from fallback secondary Groq model"

    with patch.object(client, "_call_groq", side_effect=mock_primary_call):
        t0 = time.perf_counter()
        response = client.generate(messages)
        t_elapsed = time.perf_counter() - t0

        # Must fall back immediately without waiting 90 seconds (elapsed < 2.0 seconds)
        assert t_elapsed < 2.0, f"Live call delayed by {t_elapsed:.2f}s (> 2.0s)!"
        assert response.content == "Response from fallback secondary Groq model"
        assert response.provider == "Groq (Fallback)"

