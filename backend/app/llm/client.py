"""Gemini LLM Client Module for RepoSherpa.

This module provides a minimal, isolated client wrapper around Google's official
Gen AI SDK (google-genai). It handles authentication, configuration, text
generation, and function calling interfaces while maintaining a strict boundary
between vendor-specific API code and RepoSherpa's agent engine.
"""

import copy
import os
from collections.abc import Sequence
from typing import Any
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field

from app.tools.registry import Tool, ToolRegistry

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"


class GeminiClientError(Exception):
    """Base exception for Gemini client errors."""

    pass


class GeminiConfigError(GeminiClientError):
    """Exception raised when Gemini client configuration is missing or invalid."""

    pass


class FunctionCallRequest(BaseModel):
    """Structured representation of a function call requested by the model.

    Attributes:
        name: Name of the tool to be invoked.
        arguments: Extracted arguments as a Python dictionary.
        call_id: Optional call identifier supplied by the model or SDK.
    """

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    call_id: str | None = Field(default=None)


class GeminiResponse(BaseModel):
    """Normalized response container for text and tool generation.

    Attributes:
        text: The generated text content returned by the model.
        model: The model identifier used for generation.
        function_calls: List of structured function calls requested by the model.
        raw_response: Full SDK response preserved for future multi-turn history.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    text: str = Field(default="")
    model: str
    function_calls: list[FunctionCallRequest] = Field(default_factory=list)
    raw_response: Any = Field(default=None)

    @property
    def has_function_calls(self) -> bool:
        """Return True if one or more function calls were requested."""
        return len(self.function_calls) > 0


def convert_tool_to_gemini_declaration(tool: Tool) -> types.FunctionDeclaration:
    """Convert a RepoSherpa Tool into a Gemini FunctionDeclaration.

    Args:
        tool: RepoSherpa Tool instance.

    Returns:
        google.genai.types.FunctionDeclaration containing name, description,
        and parameter schema.

    Raises:
        TypeError: If tool is not an instance of Tool.
        ValueError: If tool name, description, or parameter_schema is missing or invalid.
    """
    if not isinstance(tool, Tool):
        raise TypeError(f"Expected Tool instance, got {type(tool).__name__}.")
    if not tool.name or not tool.name.strip():
        raise ValueError("Tool name cannot be empty.")
    if not tool.description or not tool.description.strip():
        raise ValueError(f"Tool '{tool.name}' has no description.")
    if not tool.parameter_schema:
        raise ValueError(
            f"Tool '{tool.name}' has an empty or missing parameter schema. "
            "Each tool must provide an explicit parameter schema dictionary."
        )
    if not isinstance(tool.parameter_schema, dict):
        raise ValueError(
            f"Tool '{tool.name}' parameter_schema must be a dictionary, "
            f"got {type(tool.parameter_schema).__name__}."
        )
    if "type" not in tool.parameter_schema:
        raise ValueError(
            f"Tool '{tool.name}' parameter_schema must explicitly specify a 'type' (e.g., 'object')."
        )

    # CRITICAL: Only name, description, and parameter_schema are transmitted.
    # The Python callable (tool.func) is NEVER passed to Gemini.
    return types.FunctionDeclaration(
        name=tool.name.strip(),
        description=tool.description.strip(),
        parameters_json_schema=copy.deepcopy(tool.parameter_schema),
    )


class GeminiClient:
    """Wrapper for the official Google Gen AI client.

    Maintains configuration from environment variables, initializes the official
    SDK client, and provides predictable text generation and manual tool request
    methods without automatic function execution.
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
            return GeminiResponse(
                text=raw_text,
                model=self.model,
                function_calls=[],
                raw_response=response,
            )
        except Exception as exc:
            raise GeminiClientError(
                f"Gemini API error during generation with model '{self.model}': {exc}"
            ) from exc

    def generate_with_tools(
        self,
        prompt: str,
        tools: Sequence[Tool] | ToolRegistry,
    ) -> GeminiResponse:
        """Request a Gemini response equipped with tool declarations.

        Gemini inspects the tool declarations and may either produce a direct text
        answer or return structured function-call requests. No Python functions are
        executed automatically.

        Args:
            prompt: Natural language user or agent prompt.
            tools: Sequence of Tool objects or a ToolRegistry instance.

        Returns:
            GeminiResponse with generated text and/or function_calls.

        Raises:
            ValueError: If prompt is empty or tools collection is empty.
            TypeError: If tools parameter is of an unexpected type.
            GeminiClientError: If an error occurs during API communication.
        """
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty or whitespace.")

        # 1. Resolve tools collection
        if isinstance(tools, ToolRegistry):
            tool_list = tools.list_tools()
        elif isinstance(tools, (list, tuple)):
            tool_list = list(tools)
        else:
            raise TypeError(
                f"tools must be a Sequence of Tool objects or a ToolRegistry instance, got {type(tools).__name__}."
            )

        if not tool_list:
            raise ValueError("At least one Tool must be provided to generate_with_tools.")

        # 2. Convert Tool instances to Gemini FunctionDeclarations (no callables exposed)
        declarations = [convert_tool_to_gemini_declaration(t) for t in tool_list]
        gemini_tool = types.Tool(function_declarations=declarations)
        config = types.GenerateContentConfig(tools=[gemini_tool])

        # 3. Call SDK without automatic function execution
        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )
        except Exception as exc:
            raise GeminiClientError(
                f"Gemini API error during generation with tools on model '{self.model}': {exc}"
            ) from exc

        # 4. Extract text content safely from parts to avoid SDK warnings
        text_parts: list[str] = []
        if hasattr(response, "candidates") and response.candidates:
            candidate = response.candidates[0]
            if (
                hasattr(candidate, "content")
                and candidate.content
                and hasattr(candidate.content, "parts")
                and candidate.content.parts
            ):
                for p in candidate.content.parts:
                    if hasattr(p, "text") and isinstance(p.text, str) and p.text:
                        text_parts.append(p.text)

        if text_parts:
            raw_text = "".join(text_parts)
        else:
            candidate_text = getattr(response, "text", "")
            raw_text = candidate_text if isinstance(candidate_text, str) else ""

        # 5. Extract function calls if present
        parsed_function_calls: list[FunctionCallRequest] = []
        raw_calls = getattr(response, "function_calls", None)
        if raw_calls:
            for fc in raw_calls:
                name = getattr(fc, "name", "")
                args = getattr(fc, "args", {})
                if not isinstance(args, dict):
                    args = dict(args) if args else {}
                call_id = getattr(fc, "id", None)
                parsed_function_calls.append(
                    FunctionCallRequest(
                        name=name,
                        arguments=args,
                        call_id=call_id,
                    )
                )

        return GeminiResponse(
            text=raw_text,
            model=self.model,
            function_calls=parsed_function_calls,
            raw_response=response,
        )
