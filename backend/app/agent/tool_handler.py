"""Tool Call Handler Module for RepoSherpa.

This module provides the ToolCallHandler component, responsible for receiving
normalized Gemini function-call requests, executing them sequentially through
RepoSherpa's ToolExecutor, sanitizing outputs for JSON compatibility and credential
safety, and returning structured function-response containers for multi-turn
conversations.
"""

from collections.abc import Sequence
import json
import os
from pathlib import Path
import re
from typing import Any
from pydantic import BaseModel

from app.llm.client import FunctionCallRequest, FunctionResponseData
from app.tools.executor import ToolExecutionResult, ToolExecutor

_API_KEY_REGEX = re.compile(r"AIza[0-9A-Za-z\-_]{35}")


def sanitize_string(text: str) -> str:
    """Sanitize a string to avoid exposing API keys or application secrets.

    Args:
        text: Input string.

    Returns:
        String with recognized secrets redacted.
    """
    if not isinstance(text, str):
        text = str(text)

    # 1. Redact explicit GEMINI_API_KEY from environment if present
    env_api_key = os.getenv("GEMINI_API_KEY")
    if env_api_key and len(env_api_key.strip()) > 6:
        text = text.replace(env_api_key.strip(), "[REDACTED_API_KEY]")

    # 2. Redact Google API key pattern
    text = _API_KEY_REGEX.sub("[REDACTED_API_KEY]", text)
    return text


def safe_json_serialize(val: Any, seen: set[int] | None = None) -> Any:
    """Safely convert arbitrary Python outputs into JSON-serializable structures.

    Handles primitives, containers, Pydantic models, paths, bytes, sets, and
    arbitrary objects without crashing or silently dropping useful information.
    Guards against circular references.

    Args:
        val: Arbitrary value returned by a tool or component.
        seen: Internal set of visited object IDs to prevent infinite recursion.

    Returns:
        JSON-serializable data structure (dict, list, str, int, float, bool, or None).
    """
    if seen is None:
        seen = set()

    if val is None or isinstance(val, (bool, int, float)):
        return val

    if isinstance(val, str):
        return sanitize_string(val)

    # Guard against circular reference structures
    val_id = id(val)
    if val_id in seen:
        return "<circular reference>"
    seen.add(val_id)

    # Handle sequence containers
    if isinstance(val, (list, tuple, set, frozenset)):
        return [safe_json_serialize(item, seen) for item in val]

    # Handle dictionary containers
    if isinstance(val, dict):
        return {str(k): safe_json_serialize(v, seen) for k, v in val.items()}

    # Handle Pydantic models
    if isinstance(val, BaseModel):
        try:
            return safe_json_serialize(val.model_dump(mode="json"), seen)
        except Exception:
            return sanitize_string(str(val))

    # Handle filesystem paths
    if isinstance(val, (Path, os.PathLike)):
        return str(val)

    # Handle bytes
    if isinstance(val, (bytes, bytearray)):
        return sanitize_string(val.decode("utf-8", errors="replace"))

    # Handle objects with a __dict__ (dataclasses, custom domain classes)
    if hasattr(val, "__dict__") and not isinstance(val, type):
        try:
            return {
                str(k): safe_json_serialize(v, seen)
                for k, v in vars(val).items()
                if not str(k).startswith("_")
            }
        except Exception:
            return sanitize_string(str(val))

    # Verify standard JSON serialization or fallback to sanitized string representation
    try:
        json.dumps(val)
        return val
    except (TypeError, OverflowError):
        return sanitize_string(str(val))


class ToolCallHandler:
    """Dispatches Gemini function calls to ToolExecutor and normalizes results.

    Maintains a strict boundary:
    - Never invokes arbitrary Python functions or evaluates dynamic strings.
    - Uses dependency-injected ToolExecutor for all tool validations and executions.
    - Packages execution results into JSON-compatible FunctionResponseData objects.
    - Decoupled from Gemini SDK networking or API calls.
    """

    def __init__(self, executor: ToolExecutor) -> None:
        """Initialize ToolCallHandler with a ToolExecutor instance.

        Args:
            executor: Configured ToolExecutor instance.

        Raises:
            TypeError: If executor is not an instance of ToolExecutor.
        """
        if not isinstance(executor, ToolExecutor):
            raise TypeError(
                f"Expected ToolExecutor instance, got {type(executor).__name__}."
            )
        self.executor = executor

    def handle_tool_call(self, call_request: FunctionCallRequest) -> FunctionResponseData:
        """Execute a single function-call request and return structured response data.

        Args:
            call_request: Normalized FunctionCallRequest from Gemini.

        Returns:
            FunctionResponseData containing the JSON-compatible response and call ID.

        Raises:
            TypeError: If call_request is not an instance of FunctionCallRequest.
        """
        if not isinstance(call_request, FunctionCallRequest):
            raise TypeError(
                f"Expected FunctionCallRequest instance, got {type(call_request).__name__}."
            )

        tool_name = call_request.name
        arguments = call_request.arguments
        call_id = call_request.call_id

        # 1. Execute tool exclusively via ToolExecutor
        execution_result: ToolExecutionResult = self.executor.execute(
            tool_name=tool_name,
            arguments=arguments,
        )

        # 2. Format execution result into structured JSON response
        if execution_result.success:
            response_payload = {
                "output": safe_json_serialize(execution_result.output)
            }
        else:
            raw_err = execution_result.error or f"Tool '{tool_name}' execution failed."
            response_payload = {
                "error": sanitize_string(str(raw_err))
            }

        return FunctionResponseData(
            name=tool_name,
            response=response_payload,
            call_id=call_id,
            execution_result=execution_result,
        )

    def handle_tool_calls(
        self,
        call_requests: Sequence[FunctionCallRequest],
    ) -> list[FunctionResponseData]:
        """Execute a sequence of function-call requests sequentially.

        Args:
            call_requests: Sequence of FunctionCallRequest objects.

        Returns:
            List of FunctionResponseData objects in the same order as requests.

        Raises:
            TypeError: If call_requests is not a sequence or contains non-FunctionCallRequest items.
        """
        if isinstance(call_requests, (str, bytes)) or not isinstance(call_requests, Sequence):
            raise TypeError(
                f"call_requests must be a Sequence[FunctionCallRequest], got {type(call_requests).__name__}."
            )

        results: list[FunctionResponseData] = []
        for req in call_requests:
            results.append(self.handle_tool_call(req))
        return results

