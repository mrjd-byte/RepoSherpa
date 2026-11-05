"""Tests for ToolCallHandler, Gemini follow-up requests, and execution boundaries."""

import json
import os
from pathlib import Path
from unittest.mock import MagicMock
import pytest
from google.genai import types
from pydantic import BaseModel

from app.agent.tool_handler import (
    ToolCallHandler,
    safe_json_serialize,
    sanitize_string,
)
from app.llm.client import (
    FunctionCallRequest,
    FunctionResponseData,
    GeminiClient,
    GeminiClientError,
    GeminiResponse,
)
from app.tools.executor import ToolExecutor
from app.tools.registry import Tool, ToolRegistry


# ---------------------------------------------------------------------------
# Test Helpers and Mock Tools
# ---------------------------------------------------------------------------

def dummy_search_code(query: str, max_results: int = 10) -> list[str]:
    """Search source code files."""
    return [f"found {query} (max={max_results})"]


def dummy_inspect_file(path: str) -> str:
    """Inspect file content."""
    return f"content of {path}"


def dummy_failing_tool(reason: str = "fail") -> str:
    """Always raise an exception."""
    raise ZeroDivisionError(f"Simulated error: {reason}")


class SampleCustomObj:
    """Custom domain object without native JSON serialization."""

    def __init__(self, key: str, count: int) -> None:
        self.key = key
        self.count = count


class SamplePydanticModel(BaseModel):
    """Pydantic model for serialization verification."""

    name: str
    active: bool


def create_test_registry() -> ToolRegistry:
    """Create a populated ToolRegistry for handler tests."""
    reg = ToolRegistry()
    reg.register(
        Tool(
            name="search_code",
            description="Search source code files.",
            parameter_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "max_results": {"type": "integer"},
                },
                "required": ["query"],
            },
            func=dummy_search_code,
        )
    )
    reg.register(
        Tool(
            name="inspect_file",
            description="Inspect file contents.",
            parameter_schema={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
            func=dummy_inspect_file,
        )
    )
    reg.register(
        Tool(
            name="failing_tool",
            description="Tool that always raises an error.",
            parameter_schema={"type": "object", "properties": {"reason": {"type": "string"}}},
            func=dummy_failing_tool,
        )
    )
    return reg


# ---------------------------------------------------------------------------
# 1-10: ToolCallHandler Unit Tests
# ---------------------------------------------------------------------------

def test_successful_registered_tool_execution():
    """1. Test successful execution of a registered tool via ToolCallHandler."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    request = FunctionCallRequest(
        name="search_code",
        arguments={"query": "malloc_init", "max_results": 5},
        call_id="call_test_01",
    )

    response = handler.handle_tool_call(request)

    assert isinstance(response, FunctionResponseData)
    assert response.name == "search_code"
    assert response.call_id == "call_test_01"
    assert response.response == {"output": ["found malloc_init (max=5)"]}
    assert response.execution_result is not None
    assert response.execution_result.success is True


def test_unknown_tool_rejection():
    """2. Test that an unknown tool request is rejected with structured error."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    request = FunctionCallRequest(
        name="non_existent_tool",
        arguments={"any_arg": "value"},
        call_id="call_err_01",
    )

    response = handler.handle_tool_call(request)

    assert response.name == "non_existent_tool"
    assert response.call_id == "call_err_01"
    assert "error" in response.response
    assert "not found in registry" in response.response["error"]
    assert response.execution_result.success is False


def test_missing_argument_rejection():
    """3. Test that missing required arguments are rejected with structured error."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    # search_code requires 'query'
    request = FunctionCallRequest(
        name="search_code",
        arguments={},
        call_id="call_err_02",
    )

    response = handler.handle_tool_call(request)

    assert "error" in response.response
    assert "Missing required argument" in response.response["error"]
    assert response.execution_result.success is False


def test_invalid_argument_rejection():
    """4. Test that unexpected or invalid arguments are rejected with structured error."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    # search_code does not accept 'unexpected_key'
    request = FunctionCallRequest(
        name="search_code",
        arguments={"query": "malloc", "unexpected_key": 123},
        call_id="call_err_03",
    )

    response = handler.handle_tool_call(request)

    assert "error" in response.response
    assert "Unexpected argument" in response.response["error"]
    assert response.execution_result.success is False


def test_runtime_errors_from_tool_callables():
    """5. Test that tool runtime exceptions are trapped and returned as structured errors."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    request = FunctionCallRequest(
        name="failing_tool",
        arguments={"reason": "divide_zero_probe"},
        call_id="call_err_04",
    )

    response = handler.handle_tool_call(request)

    assert "error" in response.response
    assert "divide_zero_probe" in response.response["error"]
    assert response.execution_result.success is False


def test_multiple_function_calls_in_one_response():
    """6. Test sequential execution of multiple function calls in one response."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    calls = [
        FunctionCallRequest(
            name="search_code",
            arguments={"query": "realloc"},
            call_id="call_seq_01",
        ),
        FunctionCallRequest(
            name="inspect_file",
            arguments={"path": "src/alloc.c"},
            call_id="call_seq_02",
        ),
    ]

    responses = handler.handle_tool_calls(calls)

    assert len(responses) == 2
    assert responses[0].name == "search_code"
    assert responses[0].call_id == "call_seq_01"
    assert responses[0].response == {"output": ["found realloc (max=10)"]}

    assert responses[1].name == "inspect_file"
    assert responses[1].call_id == "call_seq_02"
    assert responses[1].response == {"output": "content of src/alloc.c"}


def test_correct_association_of_function_names_and_call_ids():
    """7. Test that function names and call IDs are preserved accurately across calls."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    request = FunctionCallRequest(
        name="inspect_file",
        arguments={"path": "include/malloc.h"},
        call_id="custom_id_999",
    )

    response = handler.handle_tool_call(request)

    assert response.name == "inspect_file"
    assert response.call_id == "custom_id_999"


def test_failed_tool_execution_produces_structured_function_response():
    """8. Test that failed tool executions consistently return JSON-compatible dicts with 'error'."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    req_unknown = FunctionCallRequest(name="ghost_tool", arguments={})
    resp_unknown = handler.handle_tool_call(req_unknown)

    assert isinstance(resp_unknown.response, dict)
    assert "error" in resp_unknown.response
    assert json.dumps(resp_unknown.response)  # Must be strictly JSON-serializable


def test_no_arbitrary_python_callable_can_be_executed():
    """9. CRITICAL: Test that arbitrary builtins or unregistered functions cannot be executed."""
    registry = create_test_registry()
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    # Attempting to call 'eval'
    resp_eval = handler.handle_tool_call(FunctionCallRequest(name="eval", arguments={"__source": "1+1"}))
    assert "not found in registry" in resp_eval.response["error"]

    # Attempting to call 'exec'
    resp_exec = handler.handle_tool_call(FunctionCallRequest(name="exec", arguments={"__source": "import os"}))
    assert "not found in registry" in resp_exec.response["error"]

    # Attempting to call 'system'
    resp_sys = handler.handle_tool_call(FunctionCallRequest(name="system", arguments={"command": "dir"}))
    assert "not found in registry" in resp_sys.response["error"]


def test_non_json_serializable_outputs_handled_safely():
    """10. Test that complex non-JSON types (Path, set, BaseModel, custom class, circular) are serialized."""
    # Tool returning complex outputs
    def complex_tool() -> dict:
        circular_dict: dict = {"tag": "root"}
        circular_dict["self"] = circular_dict
        return {
            "path": Path("backend/app/agent"),
            "set_values": {1, 2, 3},
            "pydantic_model": SamplePydanticModel(name="test_model", active=True),
            "custom_obj": SampleCustomObj(key="alpha", count=42),
            "binary": b"hello bytes",
            "circular": circular_dict,
        }

    registry = ToolRegistry()
    registry.register(
        Tool(
            name="complex_tool",
            description="Returns complex objects.",
            parameter_schema={"type": "object", "properties": {}},
            func=complex_tool,
        )
    )
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    response = handler.handle_tool_call(FunctionCallRequest(name="complex_tool", arguments={}))

    assert response.execution_result.success is True
    output_dict = response.response["output"]

    # Verify conversions
    assert output_dict["path"] == str(Path("backend/app/agent"))
    assert output_dict["set_values"] == [1, 2, 3]
    assert output_dict["pydantic_model"] == {"name": "test_model", "active": True}
    assert output_dict["custom_obj"] == {"key": "alpha", "count": 42}
    assert output_dict["binary"] == "hello bytes"
    assert output_dict["circular"]["self"] == "<circular reference>"

    # Assert complete JSON serializability
    dumped = json.dumps(response.response)
    assert isinstance(dumped, str)


def test_secret_scrubbing_in_tool_output():
    """Test that API credentials in outputs or errors are redacted."""
    os.environ["GEMINI_API_KEY"] = "AIzaSySecretApiKeyForTesting1234567890"

    def leaking_tool() -> str:
        return "Loaded with key: AIzaSySecretApiKeyForTesting1234567890"

    registry = ToolRegistry()
    registry.register(
        Tool(
            name="leaking_tool",
            description="Tool that leaks key.",
            parameter_schema={"type": "object", "properties": {}},
            func=leaking_tool,
        )
    )
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    response = handler.handle_tool_call(FunctionCallRequest(name="leaking_tool", arguments={}))
    assert "AIzaSySecretApiKeyForTesting1234567890" not in response.response["output"]
    assert "[REDACTED_API_KEY]" in response.response["output"]


# ---------------------------------------------------------------------------
# Integration: Gemini Follow-Up Request Tests
# ---------------------------------------------------------------------------

def test_followup_preserves_original_model_turn_and_prompt():
    """Test that send_function_responses preserves prompt, original model turn, and tool responses."""
    # Build simulated prior turn
    mock_fc = types.FunctionCall(name="search_code", args={"query": "malloc"}, id="call_fc_100")
    model_part = types.Part(function_call=mock_fc)
    model_content = types.Content(role="model", parts=[model_part])
    candidate = types.Candidate(content=model_content)
    raw_response = types.GenerateContentResponse(candidates=[candidate])

    prev_response = GeminiResponse(
        text="",
        model="gemini-3.8-flash",
        function_calls=[FunctionCallRequest(name="search_code", arguments={"query": "malloc"}, call_id="call_fc_100")],
        raw_response=raw_response,
        prompt="Where is malloc implemented?",
    )

    function_resp = FunctionResponseData(
        name="search_code",
        response={"output": ["found in alloc.c"]},
        call_id="call_fc_100",
    )

    mock_sdk = MagicMock()
    mock_next_sdk_resp = MagicMock()
    mock_next_sdk_resp.text = "Malloc is implemented in alloc.c."
    mock_next_sdk_resp.function_calls = None
    mock_next_sdk_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_next_sdk_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    followup_resp = client.send_function_responses(
        previous_response=prev_response,
        function_responses=[function_resp],
    )

    # Verify SDK invocation arguments
    call_args = mock_sdk.models.generate_content.call_args
    assert call_args is not None
    contents = call_args.kwargs["contents"]

    # Verify 3-part conversation structure: [user prompt, model call, user tool response]
    assert len(contents) == 3
    # Turn 1: user prompt
    assert contents[0].role == "user"
    assert contents[0].parts[0].text == "Where is malloc implemented?"
    # Turn 2: model turn with function call preserved intact
    assert contents[1].role == "model"
    assert contents[1].parts[0].function_call.name == "search_code"
    assert contents[1].parts[0].function_call.id == "call_fc_100"
    # Turn 3: user turn with function response
    assert contents[2].role == "user"
    assert contents[2].parts[0].function_response.name == "search_code"
    assert contents[2].parts[0].function_response.id == "call_fc_100"
    assert contents[2].parts[0].function_response.response == {"output": ["found in alloc.c"]}

    # Verify normalized result
    assert followup_resp.text == "Malloc is implemented in alloc.c."
    assert followup_resp.has_function_calls is False
    assert followup_resp.raw_response is mock_next_sdk_resp


def test_followup_retains_tool_declarations_and_disables_automatic_execution():
    """Test that tool declarations are retained in follow-up and automatic function calling is disabled."""
    model_content = types.Content(
        role="model",
        parts=[types.Part(function_call=types.FunctionCall(name="search_code", args={"query": "test"}))],
    )
    raw_response = types.GenerateContentResponse(candidates=[types.Candidate(content=model_content)])

    prev_response = GeminiResponse(
        text="",
        model="gemini-3.8-flash",
        function_calls=[FunctionCallRequest(name="search_code", arguments={"query": "test"})],
        raw_response=raw_response,
        prompt="Search codebase",
    )

    registry = create_test_registry()
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = MagicMock(text="Followup text", function_calls=None, candidates=[])
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    function_resp = FunctionResponseData(
        name="search_code",
        response={"output": "results"},
    )

    client.send_function_responses(
        previous_response=prev_response,
        function_responses=[function_resp],
        tools=registry,
    )

    call_args = mock_sdk.models.generate_content.call_args
    config = call_args.kwargs["config"]

    # Verify tool declarations are retained
    assert config.tools is not None
    assert len(config.tools[0].function_declarations) == 3

    # Verify automatic function execution remains disabled
    assert config.automatic_function_calling is not None
    assert config.automatic_function_calling.disable is True


def test_followup_sdk_api_errors_handled_appropriately():
    """Test that API communication errors during follow-up are wrapped in GeminiClientError."""
    model_content = types.Content(
        role="model",
        parts=[types.Part(function_call=types.FunctionCall(name="search_code", args={"query": "test"}))],
    )
    raw_response = types.GenerateContentResponse(candidates=[types.Candidate(content=model_content)])
    prev_response = GeminiResponse(
        text="",
        model="gemini-3.8-flash",
        raw_response=raw_response,
        prompt="Test prompt",
    )

    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.side_effect = RuntimeError("503 Backend Timeout")
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    function_resp = FunctionResponseData(name="search_code", response={"output": "results"})

    with pytest.raises(GeminiClientError, match="503 Backend Timeout"):
        client.send_function_responses(
            previous_response=prev_response,
            function_responses=[function_resp],
        )


def test_followup_validation_checks():
    """Test validation guards on send_function_responses inputs."""
    mock_sdk = MagicMock()
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    # Missing raw_response
    prev_invalid = GeminiResponse(text="", model="gemini-3.8-flash", raw_response=None, prompt="Prompt")
    with pytest.raises(ValueError, match="raw_response is None"):
        client.send_function_responses(prev_invalid, [FunctionResponseData(name="a", response={})])

    # Missing prompt
    model_content = types.Content(role="model", parts=[])
    raw_response = types.GenerateContentResponse(candidates=[types.Candidate(content=model_content)])
    prev_no_prompt = GeminiResponse(text="", model="gemini-3.8-flash", raw_response=raw_response, prompt=None)
    with pytest.raises(ValueError, match="Original user prompt cannot be empty"):
        client.send_function_responses(prev_no_prompt, [FunctionResponseData(name="a", response={})])

    # Empty function responses
    with pytest.raises(ValueError, match="At least one function response must be provided"):
        client.send_function_responses(
            GeminiResponse(text="", model="m", raw_response=raw_response, prompt="p"),
            [],
        )


# ---------------------------------------------------------------------------
# Section 8: Complete Round-Trip Demonstration Test
# ---------------------------------------------------------------------------

def test_round_trip_demonstration_mocked():
    """Demonstrate a complete mocked round trip from tool call to follow-up answer."""
    # 1. Registered math tool
    def add(a: int, b: int) -> int:
        return a + b

    tool = Tool(
        name="add",
        description="Add two integers together.",
        parameter_schema={
            "type": "object",
            "properties": {
                "a": {"type": "integer"},
                "b": {"type": "integer"},
            },
            "required": ["a", "b"],
        },
        func=add,
    )
    registry = ToolRegistry()
    registry.register(tool)
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)

    # 2. Simulated Gemini response with function call: add(a=10, b=20)
    mock_fc = types.FunctionCall(
        name="add",
        args={"a": 10, "b": 20},
        id="call_add_123",
    )
    model_turn_content = types.Content(
        role="model",
        parts=[types.Part(function_call=mock_fc)],
    )
    sdk_initial_resp = types.GenerateContentResponse(
        candidates=[types.Candidate(content=model_turn_content)]
    )

    initial_gemini_response = GeminiResponse(
        text="",
        model="gemini-3.8-flash",
        function_calls=[
            FunctionCallRequest(
                name="add",
                arguments={"a": 10, "b": 20},
                call_id="call_add_123",
            )
        ],
        raw_response=sdk_initial_resp,
        prompt="What is 10 plus 20?",
    )

    # 3. ToolCallHandler receives the request and executes via ToolExecutor
    function_call_req = initial_gemini_response.function_calls[0]
    function_response_data = handler.handle_tool_call(function_call_req)

    # 4. Verification of tool execution output
    assert function_response_data.name == "add"
    assert function_response_data.call_id == "call_add_123"
    assert function_response_data.response == {"output": 30}
    assert function_response_data.execution_result.success is True
    assert function_response_data.execution_result.output == 30

    # 5. Send function response back to Gemini in follow-up turn
    mock_sdk = MagicMock()
    mock_final_sdk_resp = MagicMock()
    mock_final_sdk_resp.text = "10 plus 20 is 30."
    mock_final_sdk_resp.function_calls = None
    mock_final_sdk_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_final_sdk_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    final_response = client.send_function_responses(
        previous_response=initial_gemini_response,
        function_responses=[function_response_data],
        tools=registry,
    )

    # 6. Verify final synthesis
    assert final_response.text == "10 plus 20 is 30."
    assert final_response.has_function_calls is False
    assert final_response.raw_response is mock_final_sdk_resp

