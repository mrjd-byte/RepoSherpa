"""Unit tests for GeminiClient using mocking (no real API calls)."""

from unittest.mock import MagicMock, patch
import pytest

from app.llm.client import (
    DEFAULT_GEMINI_MODEL,
    GeminiClient,
    GeminiClientError,
    GeminiConfigError,
    GeminiResponse,
)


def test_missing_api_key_raises_config_error(monkeypatch: pytest.MonkeyPatch):
    """Test that missing API key raises a clear GeminiConfigError."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with pytest.raises(GeminiConfigError, match="Missing GEMINI_API_KEY"):
        GeminiClient(api_key=None)


def test_client_initializes_with_configured_api_key():
    """Test that the client initializes the underlying SDK with the configured key."""
    with patch("app.llm.client.genai.Client") as mock_sdk_client_cls:
        client = GeminiClient(api_key="mock-api-key-12345")

        mock_sdk_client_cls.assert_called_once_with(api_key="mock-api-key-12345")
        assert client.api_key == "mock-api-key-12345"


def test_configured_model_is_selected_correctly():
    """Test that explicit or environment-configured model is respected."""
    mock_sdk = MagicMock()

    # Via direct argument
    client_arg = GeminiClient(
        api_key="mock-key",
        model="custom-gemini-test-model",
        client=mock_sdk,
    )
    assert client_arg.model == "custom-gemini-test-model"


def test_configured_model_from_env(monkeypatch: pytest.MonkeyPatch):
    """Test that model configured in GEMINI_MODEL is loaded."""
    mock_sdk = MagicMock()
    monkeypatch.setenv("GEMINI_MODEL", "gemini-custom-env")

    client_env = GeminiClient(api_key="mock-key", client=mock_sdk)
    assert client_env.model == "gemini-custom-env"


def test_default_model_used_when_unconfigured(monkeypatch: pytest.MonkeyPatch):
    """Test that gemini-3.8-flash is used as the default model when unconfigured."""
    mock_sdk = MagicMock()
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    assert client.model == DEFAULT_GEMINI_MODEL
    assert client.model == "gemini-3.8-flash"


def test_text_generation_calls_sdk_correctly():
    """Test that generate_text formats and invokes models.generate_content."""
    mock_sdk = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "malloc allocates dynamic heap memory."
    mock_sdk.models.generate_content.return_value = mock_response

    client = GeminiClient(
        api_key="mock-key",
        model="gemini-3.8-flash",
        client=mock_sdk,
    )

    result = client.generate_text("Explain malloc in C.")

    mock_sdk.models.generate_content.assert_called_once_with(
        model="gemini-3.8-flash",
        contents="Explain malloc in C.",
    )
    assert isinstance(result, GeminiResponse)
    assert result.text == "malloc allocates dynamic heap memory."
    assert result.model == "gemini-3.8-flash"


def test_successful_response_normalization():
    """Test that responses with None text are normalized to empty string."""
    mock_sdk = MagicMock()
    mock_response = MagicMock()
    mock_response.text = None
    mock_sdk.models.generate_content.return_value = mock_response

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_text("Empty response test")

    assert isinstance(result, GeminiResponse)
    assert result.text == ""
    assert result.model == DEFAULT_GEMINI_MODEL


def test_empty_prompt_rejected():
    """Test that an empty prompt raises ValueError before any API invocation."""
    mock_sdk = MagicMock()
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    with pytest.raises(ValueError, match="Prompt cannot be empty"):
        client.generate_text("   ")

    assert mock_sdk.models.generate_content.call_count == 0


def test_api_errors_are_surfaced_with_context():
    """Test that underlying SDK exceptions are wrapped with context in GeminiClientError."""
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.side_effect = RuntimeError(
        "Rate limit exceeded (HTTP 429)"
    )

    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    with pytest.raises(GeminiClientError) as exc_info:
        client.generate_text("Test prompt")

    assert "Gemini API error during generation" in str(exc_info.value)
    assert "Rate limit exceeded (HTTP 429)" in str(exc_info.value)
    assert client.model in str(exc_info.value)

