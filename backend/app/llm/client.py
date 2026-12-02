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


class FunctionResponseData(BaseModel):
    """Structured container representing a function execution response for Gemini.

    Attributes:
        name: Name of the function executed.
        response: JSON-compatible dictionary containing 'output' or 'error'.
        call_id: Optional call ID matching the corresponding function call.
        execution_result: Optional ToolExecutionResult for internal tracking.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    response: dict[str, Any]
    call_id: str | None = Field(default=None)
    execution_result: Any = Field(default=None)


class GeminiResponse(BaseModel):
    """Normalized response container for text and tool generation.

    Attributes:
        text: The generated text content returned by the model.
        model: The model identifier used for generation.
        function_calls: List of structured function calls requested by the model.
        raw_response: Full SDK response preserved for future multi-turn history.
        prompt: Original user prompt initiating or continuing the turn.
        conversation_history: Ordered SDK Content turns sent up through the prior turn.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    text: str = Field(default="")
    model: str
    function_calls: list[FunctionCallRequest] = Field(default_factory=list)
    raw_response: Any = Field(default=None)
    prompt: str | None = Field(default=None)
    conversation_history: list[Any] = Field(default_factory=list)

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
                prompt=prompt,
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
        elif isinstance(tools, Sequence) and not isinstance(tools, (str, bytes)):
            tool_list = list(tools)
            for t in tool_list:
                if not isinstance(t, Tool):
                    raise TypeError(
                        f"All elements in tools sequence must be Tool instances, got {type(t).__name__}."
                    )
        else:
            raise TypeError(
                f"tools must be a Sequence[Tool] (excluding str/bytes) or a ToolRegistry instance, got {type(tools).__name__}."
            )

        if not tool_list:
            raise ValueError("At least one Tool must be provided to generate_with_tools.")

        # 2. Convert Tool instances to Gemini FunctionDeclarations (no callables exposed)
        declarations = [convert_tool_to_gemini_declaration(t) for t in tool_list]
        gemini_tool = types.Tool(function_declarations=declarations)
        config = types.GenerateContentConfig(
            tools=[gemini_tool],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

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

        initial_user_turn = types.Content(
            role="user",
            parts=[types.Part.from_text(text=prompt.strip())],
        )
        return self._normalize_response(
            response,
            prompt=prompt,
            conversation_history=[initial_user_turn],
        )

    def _normalize_response(
        self,
        response: Any,
        prompt: str | None = None,
        conversation_history: list[Any] | None = None,
    ) -> GeminiResponse:
        """Normalize an SDK response object into a GeminiResponse container."""
        # 1. Extract text content safely from parts to avoid SDK warnings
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

        # 2. Extract function calls if present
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
            prompt=prompt,
            conversation_history=list(conversation_history) if conversation_history else [],
        )

    def send_function_responses(
        self,
        previous_response: GeminiResponse,
        function_responses: Sequence[FunctionResponseData],
        tools: Sequence[Tool] | ToolRegistry | None = None,
        original_prompt: str | None = None,
    ) -> GeminiResponse:
        """Send tool execution responses back to Gemini in a follow-up conversation turn.

        Preserves the complete multi-turn conversational context:
        1. Original user prompt.
        2. Original Gemini response (with function call parts from raw_response).
        3. Function response parts submitted as the subsequent user turn.

        Args:
            previous_response: The GeminiResponse containing the function call request
                and the preserved raw SDK response.
            function_responses: Sequence of FunctionResponseData containing tool outputs.
            tools: Optional tools or ToolRegistry to retain tool declarations in this turn.
            original_prompt: Optional override for the initial user prompt. If omitted,
                uses previous_response.prompt.

        Returns:
            GeminiResponse containing the subsequent model response.

        Raises:
            ValueError: If previous_response is invalid, prompt is empty, or function_responses is empty.
            TypeError: If function_responses or tools are of unexpected types.
            GeminiClientError: If an error occurs during API communication.
        """
        # 1. Resolve and validate prompt
        prompt_text = original_prompt or previous_response.prompt
        if not prompt_text or not prompt_text.strip():
            raise ValueError(
                "Original user prompt cannot be empty. Provide original_prompt or "
                "ensure previous_response.prompt is set."
            )

        # 2. Extract original model content from raw_response
        if previous_response.raw_response is None:
            raise ValueError(
                "previous_response.raw_response is None. Multi-turn follow-up requires "
                "the preserved original SDK response."
            )

        model_content = None
        raw_resp = previous_response.raw_response
        if hasattr(raw_resp, "candidates") and raw_resp.candidates:
            candidate = raw_resp.candidates[0]
            if hasattr(candidate, "content") and candidate.content is not None:
                model_content = candidate.content
        elif isinstance(raw_resp, types.Content):
            model_content = raw_resp

        if model_content is None:
            raise ValueError(
                "Unable to extract model candidate content from previous_response.raw_response."
            )

        # 3. Validate and build function response parts
        if not function_responses:
            raise ValueError("At least one function response must be provided.")
        if isinstance(function_responses, (str, bytes)):
            raise TypeError(
                f"function_responses must be a Sequence[FunctionResponseData], got {type(function_responses).__name__}."
            )

        function_parts: list[types.Part] = []
        for fr in function_responses:
            if isinstance(fr, FunctionResponseData):
                fn_name = fr.name
                fn_resp = fr.response
                fn_call_id = fr.call_id
            elif isinstance(fr, dict):
                fn_name = fr.get("name")
                fn_resp = fr.get("response", {})
                fn_call_id = fr.get("call_id")
            else:
                raise TypeError(
                    f"Expected FunctionResponseData or dict, got {type(fr).__name__}."
                )

            if not fn_name or not str(fn_name).strip():
                raise ValueError("Function response must specify a valid function name.")
            if not isinstance(fn_resp, dict):
                raise ValueError(
                    f"Function response payload for '{fn_name}' must be a dictionary, got {type(fn_resp).__name__}."
                )

            fr_obj = types.FunctionResponse(
                name=str(fn_name).strip(),
                response=fn_resp,
                id=fn_call_id,
            )
            function_parts.append(types.Part(function_response=fr_obj))

        # 4. Assemble contents preserving any prior multi-turn conversation history
        if previous_response.conversation_history:
            contents: list[Any] = list(previous_response.conversation_history)
        else:
            user_turn = types.Content(
                role="user",
                parts=[types.Part.from_text(text=prompt_text.strip())],
            )
            contents = [user_turn]

        tool_turn = types.Content(
            role="user",
            parts=function_parts,
        )
        contents.append(model_content)
        contents.append(tool_turn)

        # 5. Build configuration (retaining tools if supplied)
        config_kwargs: dict[str, Any] = {
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
        }
        if tools is not None:
            if isinstance(tools, ToolRegistry):
                tool_list = tools.list_tools()
            elif isinstance(tools, Sequence) and not isinstance(tools, (str, bytes)):
                tool_list = list(tools)
                for t in tool_list:
                    if not isinstance(t, Tool):
                        raise TypeError(
                            f"All elements in tools sequence must be Tool instances, got {type(t).__name__}."
                        )
            else:
                raise TypeError(
                    f"tools must be a Sequence[Tool] (excluding str/bytes) or a ToolRegistry instance, got {type(tools).__name__}."
                )

            if tool_list:
                declarations = [convert_tool_to_gemini_declaration(t) for t in tool_list]
                gemini_tool = types.Tool(function_declarations=declarations)
                config_kwargs["tools"] = [gemini_tool]

        config = types.GenerateContentConfig(**config_kwargs)

        # 6. Call SDK
        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            raise GeminiClientError(
                f"Gemini API error during follow-up generation with model '{self.model}': {exc}"
            ) from exc

        # 7. Normalize response and retain accumulated conversation history
        return self._normalize_response(
            response,
            prompt=prompt_text.strip(),
            conversation_history=contents,
        )
