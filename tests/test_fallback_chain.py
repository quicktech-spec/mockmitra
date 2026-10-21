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
