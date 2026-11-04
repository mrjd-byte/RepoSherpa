"""Gemini LLM Client Module for RepoSherpa.

This module provides a minimal, isolated client wrapper around Google's official
Gen AI SDK (google-genai). It handles authentication, configuration, and text
generation while maintaining a strict boundary between vendor-specific API code
and RepoSherpa's agent engine.
"""

import os
from typing import Any
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"


class GeminiClientError(Exception):
    """Base exception for Gemini client errors."""

    pass


class GeminiConfigError(GeminiClientError):
    """Exception raised when Gemini client configuration is missing or invalid."""

    pass


class GeminiResponse(BaseModel):
    """Normalized response container for text generation.

    Attributes:
        text: The generated text content returned by the model.
        model: The model identifier used for generation.
    """

    text: str = Field(default="")
    model: str


class GeminiClient:
    """Wrapper for the official Google Gen AI client.

    Maintains configuration from environment variables, initializes the official
    SDK client, and provides predictable text generation methods.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        client: Any | None = None,
    ) -> None:
        """Initialize the Gemini client.

        Args:
            api_key: Optional API key override. If not provided, read from GEMINI_API_KEY.
            model: Optional model identifier override. If not provided, read from GEMINI_MODEL.
            client: Optional pre-configured Gen AI SDK client (primarily for testing/mocking).

        Raises:
            GeminiConfigError: If no API key is provided and GEMINI_API_KEY is not set.
        """
        # Ensure local environment variables are loaded
        load_dotenv()

        # 1. Resolve API key
        resolved_api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not resolved_api_key or not resolved_api_key.strip():
            raise GeminiConfigError(
                "Missing GEMINI_API_KEY. Please configure GEMINI_API_KEY in your environment or backend/.env file."
            )
        self.api_key = resolved_api_key.strip()

        # 2. Resolve model name
        resolved_model = model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL
        self.model = resolved_model.strip()

        # 3. Initialize SDK client
        if client is not None:
            self._client = client
        else:
            self._client = genai.Client(api_key=self.api_key)

    def generate_text(self, prompt: str) -> GeminiResponse:
        """Generate a text response for the supplied prompt.

        Args:
            prompt: Text prompt to send to the Gemini model.

        Returns:
            GeminiResponse containing the generated text and model name.

        Raises:
            ValueError: If the prompt is empty or whitespace.
            GeminiClientError: If an error occurs during API communication.
        """
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty or whitespace.")

        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
            )
            raw_text = response.text if response.text is not None else ""
            return GeminiResponse(text=raw_text, model=self.model)
        except Exception as exc:
            raise GeminiClientError(
                f"Gemini API error during generation with model '{self.model}': {exc}"
            ) from exc

