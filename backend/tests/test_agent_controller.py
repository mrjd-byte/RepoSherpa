"""Tests for AgentController investigation lifecycle and multi-turn execution loop."""

from unittest.mock import MagicMock
import pytest
from google.genai import types

from app.agent.controller import AgentController, DEFAULT_MAX_ITERATIONS
from app.agent.state import AgentState, AgentStatus
from app.agent.tool_handler import ToolCallHandler
from app.llm.client import (
    FunctionCallRequest,
    GeminiClient,
    GeminiClientError,
    GeminiResponse,
)
from app.tools.executor import ToolExecutor
from app.tools.registry import Tool, ToolRegistry


# ---------------------------------------------------------------------------
# Test Helpers
# ---------------------------------------------------------------------------

def dummy_search_code(query: str) -> list[str]:
    """Dummy repository code search tool."""
    return [f"match:{query}@src/alloc.c:42"]


def dummy_inspect_file(path: str) -> str:
    """Dummy repository file inspection tool."""
    return f"void *malloc(size_t size) {{ /* from {path} */ }}"


def dummy_failing_tool(target: str) -> str:
    """Dummy tool that raises a runtime error."""
    raise RuntimeError(f"Cannot parse {target}")


def create_dummy_registry() -> ToolRegistry:
    """Build a ToolRegistry with simple dummy tools."""
    registry = ToolRegistry()
    registry.register(
        Tool(
            name="search_code",
            description="Search repository source files.",
            parameter_schema={
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
            func=dummy_search_code,
        )
    )
    registry.register(
        Tool(
            name="inspect_file",
            description="Inspect a source file.",
            parameter_schema={
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
            func=dummy_inspect_file,
        )
    )
    registry.register(
        Tool(
            name="failing_tool",
            description="A tool that fails at runtime.",
            parameter_schema={
                "type": "object",
                "properties": {"target": {"type": "string"}},
                "required": ["target"],
            },
            func=dummy_failing_tool,
        )
    )
    return registry


def make_sdk_function_call_response(
    calls: list[tuple[str, dict, str | None]],
) -> types.GenerateContentResponse:
    """Construct a realistic Google Gen AI SDK response with function_call parts."""
    parts = [
        types.Part(
            function_call=types.FunctionCall(
                name=name,
                args=args,
                id=call_id,
            )
        )
        for name, args, call_id in calls
    ]
    content = types.Content(role="model", parts=parts)
    candidate = types.Candidate(content=content)
    return types.GenerateContentResponse(candidates=[candidate])


def make_sdk_text_response(text: str) -> types.GenerateContentResponse:
    """Construct a realistic Google Gen AI SDK response with text content."""
    content = types.Content(
        role="model",
        parts=[types.Part.from_text(text=text)],
    )
    candidate = types.Candidate(content=content)
    return types.GenerateContentResponse(candidates=[candidate])


def build_controller_with_mock_sdk(
    sdk_side_effects: list[object],
    registry: ToolRegistry | None = None,
    max_iterations: int = DEFAULT_MAX_ITERATIONS,
    api_key: str = "AIzaSyTestControllerSecretKey1234567890",
) -> tuple[AgentController, MagicMock, ToolRegistry, ToolExecutor, ToolCallHandler]:
    """Assemble AgentController using real GeminiClient, ToolRegistry, ToolExecutor, and ToolCallHandler."""
    reg = registry or create_dummy_registry()
    executor = ToolExecutor(reg)
    handler = ToolCallHandler(executor)

    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.side_effect = sdk_side_effects
    gemini_client = GeminiClient(api_key=api_key, client=mock_sdk)

    controller = AgentController(
        gemini_client=gemini_client,
        tool_registry=reg,
        tool_handler=handler,
        max_iterations=max_iterations,
    )
    return controller, mock_sdk, reg, executor, handler


# ---------------------------------------------------------------------------
# 1. Dependency Injection & Initialization
# ---------------------------------------------------------------------------

def test_controller_initializes_with_dependencies():
    """1. Controller initializes cleanly with injected dependencies."""
    reg = create_dummy_registry()
    executor = ToolExecutor(reg)
    handler = ToolCallHandler(executor)
    mock_sdk = MagicMock()
    gemini_client = GeminiClient(api_key="mock-key", client=mock_sdk)

    controller = AgentController(
        gemini_client=gemini_client,
        tool_registry=reg,
        tool_handler=handler,
        max_iterations=5,
    )

    assert controller.gemini_client is gemini_client
    assert controller.tool_registry is reg
    assert controller.tool_handler is handler
    assert controller.max_iterations == 5


def test_controller_rejects_invalid_dependencies_or_max_iterations():
    """Controller rejects invalid dependencies or non-positive max_iterations."""
    reg = create_dummy_registry()
    handler = ToolCallHandler(ToolExecutor(reg))
    gemini_client = GeminiClient(api_key="mock-key", client=MagicMock())

    with pytest.raises(TypeError, match="gemini_client"):
        AgentController(None, reg, handler)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="tool_registry"):
        AgentController(gemini_client, None, handler)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="tool_handler"):
        AgentController(gemini_client, reg, None)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="max_iterations"):
        AgentController(gemini_client, reg, handler, max_iterations=0)

    with pytest.raises(ValueError, match="max_iterations"):
        AgentController(gemini_client, reg, handler, max_iterations=True)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 2-4. State Creation, Transition to RUNNING, Initial Gemini Dispatch
# ---------------------------------------------------------------------------

def test_new_investigation_creates_valid_agent_state():
    """2. New investigation creates a valid AgentState with PENDING initial status."""
    controller, _, _, _, _ = build_controller_with_mock_sdk([])

    state = controller.create_initial_state(
        user_query="How does malloc work?",
        repository_id="repo-c-alloc",
        session_id="sess-001",
    )

    assert isinstance(state, AgentState)
    assert state.session_id == "sess-001"
    assert state.repository_id == "repo-c-alloc"
    assert state.user_query == "How does malloc work?"
    assert state.status == AgentStatus.PENDING
    assert state.iteration == 0
    assert state.observations == []
    assert state.tool_history == []
    assert state.final_answer is None

    with pytest.raises(ValueError, match="user_query"):
        controller.create_initial_state("   ", "repo-c-alloc")

    with pytest.raises(ValueError, match="repository_id"):
        controller.create_initial_state("How does malloc work?", "")


def test_initial_state_transitions_to_running_and_gemini_receives_query_and_tools():
    """3 & 4. State transitions to RUNNING before Gemini receives the query and registered tools."""
    reg = create_dummy_registry()
    handler = ToolCallHandler(ToolExecutor(reg))
    gemini_client = GeminiClient(api_key="mock-key", client=MagicMock())
    controller = AgentController(gemini_client, reg, handler)

    observed_status_during_call: list[AgentStatus] = []
    original_create = controller.create_initial_state
    created_states: list[AgentState] = []

    def spy_create(*args, **kwargs) -> AgentState:
        st = original_create(*args, **kwargs)
        created_states.append(st)
        return st

    controller.create_initial_state = spy_create  # type: ignore[method-assign]

    def fake_generate_content(**kwargs):
        observed_status_during_call.append(created_states[0].status)
        return make_sdk_text_response("malloc allocates heap blocks.")

    gemini_client._client.models.generate_content.side_effect = fake_generate_content

    final_state = controller.run(
        user_query="Explain malloc",
        repository_id="repo-alloc",
        session_id="sess-run-check",
    )

    # Transitioned to RUNNING before calling Gemini
    assert observed_status_during_call == [AgentStatus.RUNNING]

    # Gemini received the user query and available tools
    call_args = gemini_client._client.models.generate_content.call_args
    assert call_args.kwargs["contents"] == "Explain malloc"
    declarations = call_args.kwargs["config"].tools[0].function_declarations
    assert {d.name for d in declarations} == {"search_code", "inspect_file", "failing_tool"}
    assert call_args.kwargs["config"].automatic_function_calling.disable is True

    assert final_state.status == AgentStatus.COMPLETED


# ---------------------------------------------------------------------------
# 5-9 & 12. Function Call Handling, State Updates, Multi-Turn Interface, Completion
# ---------------------------------------------------------------------------

def test_single_function_call_loop_updates_state_and_completes():
    """5, 6, 7, 8, 9, 12. Single tool round updates observations, tool_history, iteration, and completes."""
    sdk_turn_1 = make_sdk_function_call_response(
        [("search_code", {"query": "malloc"}, "call_1")]
    )
    sdk_turn_2 = make_sdk_text_response("malloc is defined at src/alloc.c:42.")

    controller, mock_sdk, reg, _, handler = build_controller_with_mock_sdk(
        [sdk_turn_1, sdk_turn_2]
    )

    spy_handler = MagicMock(wraps=handler)
    controller.tool_handler = spy_handler

    state = controller.run(
        user_query="Where is malloc defined?",
        repository_id="repo-alloc",
    )

    # 5. Function call passed through ToolCallHandler
    assert spy_handler.handle_tool_calls.call_count == 1
    dispatched_requests = spy_handler.handle_tool_calls.call_args.args[0]
    assert len(dispatched_requests) == 1
    assert dispatched_requests[0].name == "search_code"
    assert dispatched_requests[0].arguments == {"query": "malloc"}
    assert dispatched_requests[0].call_id == "call_1"

    # 6. Observations populated with tool output
    assert len(state.observations) == 1
    assert state.observations[0] == {
        "iteration": 1,
        "tool_name": "search_code",
        "output": ["match:malloc@src/alloc.c:42"],
    }

    # 7. Tool history populated accurately
    assert len(state.tool_history) == 1
    assert state.tool_history[0] == {
        "iteration": 1,
        "tool_name": "search_code",
        "arguments": {"query": "malloc"},
        "call_id": "call_1",
        "success": True,
        "result": ["match:malloc@src/alloc.c:42"],
        "error": None,
    }

    # 8. Iteration counter reflects 1 function-calling round
    assert state.iteration == 1

    # 9. Multi-turn SDK call preserved prompt, original model turn, and function response
    assert mock_sdk.models.generate_content.call_count == 2
    followup_call = mock_sdk.models.generate_content.call_args_list[1]
    followup_contents = followup_call.kwargs["contents"]
    assert len(followup_contents) == 3
    assert followup_contents[0].role == "user"
    assert followup_contents[0].parts[0].text == "Where is malloc defined?"
    assert followup_contents[1].role == "model"
    assert followup_contents[1].parts[0].function_call.name == "search_code"
    assert followup_contents[1].parts[0].function_call.id == "call_1"
    assert followup_contents[2].role == "user"
    assert followup_contents[2].parts[0].function_response.name == "search_code"
    assert followup_contents[2].parts[0].function_response.id == "call_1"
    assert followup_contents[2].parts[0].function_response.response == {
        "output": ["match:malloc@src/alloc.c:42"]
    }

    # 12. Normal text response completes investigation
    assert state.status == AgentStatus.COMPLETED
    assert state.final_answer == "malloc is defined at src/alloc.c:42."


def test_normal_text_response_without_tools_completes_immediately():
    """12. Direct text answer completes with iteration=0."""
    sdk_turn_1 = make_sdk_text_response("This repository implements a custom slab allocator.")
    controller, mock_sdk, _, _, _ = build_controller_with_mock_sdk([sdk_turn_1])

    state = controller.run(
        user_query="What does this repo do?",
        repository_id="repo-slab",
    )

    assert state.status == AgentStatus.COMPLETED
    assert state.final_answer == "This repository implements a custom slab allocator."
    assert state.iteration == 0
    assert state.observations == []
    assert state.tool_history == []
    assert mock_sdk.models.generate_content.call_count == 1


# ---------------------------------------------------------------------------
# 10 & 11. Multiple Tools in One Turn & Sequential Multi-Turn Tool Requests
# ---------------------------------------------------------------------------

def test_multiple_tools_in_single_response():
    """10. Gemini can request multiple tools in a single response."""
    sdk_turn_1 = make_sdk_function_call_response(
        [
            ("search_code", {"query": "realloc"}, "call_a"),
            ("inspect_file", {"path": "src/alloc.c"}, "call_b"),
        ]
    )
    sdk_turn_2 = make_sdk_text_response("Analyzed realloc and src/alloc.c.")

    controller, mock_sdk, _, _, _ = build_controller_with_mock_sdk(
        [sdk_turn_1, sdk_turn_2]
    )

    state = controller.run(
        user_query="Trace realloc in src/alloc.c",
        repository_id="repo-alloc",
    )

    assert state.status == AgentStatus.COMPLETED
    assert state.iteration == 1
    assert len(state.observations) == 2
    assert len(state.tool_history) == 2
    assert state.tool_history[0]["tool_name"] == "search_code"
    assert state.tool_history[1]["tool_name"] == "inspect_file"

    followup_contents = mock_sdk.models.generate_content.call_args_list[1].kwargs["contents"]
    assert len(followup_contents[2].parts) == 2
    assert followup_contents[2].parts[0].function_response.name == "search_code"
    assert followup_contents[2].parts[1].function_response.name == "inspect_file"


def test_multi_round_tool_requests_preserve_full_conversation_history():
    """11. Gemini can request another tool after receiving an earlier result with full history preserved."""
    sdk_turn_1 = make_sdk_function_call_response(
        [("search_code", {"query": "malloc"}, "call_r1")]
    )
    sdk_turn_2 = make_sdk_function_call_response(
        [("inspect_file", {"path": "src/alloc.c"}, "call_r2")]
    )
    sdk_turn_3 = make_sdk_text_response("malloc reserves a header and returns the user pointer.")

    controller, mock_sdk, _, _, _ = build_controller_with_mock_sdk(
        [sdk_turn_1, sdk_turn_2, sdk_turn_3]
    )

    state = controller.run(
        user_query="How does malloc work?",
        repository_id="repo-alloc",
    )

    assert state.status == AgentStatus.COMPLETED
    assert state.iteration == 2
    assert state.final_answer == "malloc reserves a header and returns the user pointer."
    assert len(state.observations) == 2
    assert [obs["tool_name"] for obs in state.observations] == ["search_code", "inspect_file"]
    assert [h["iteration"] for h in state.tool_history] == [1, 2]

    # Verify the 3rd SDK call includes ALL prior turns:
    # [user prompt, model call 1, user tool resp 1, model call 2, user tool resp 2]
    assert mock_sdk.models.generate_content.call_count == 3
    third_call_contents = mock_sdk.models.generate_content.call_args_list[2].kwargs["contents"]
    assert len(third_call_contents) == 5
    assert third_call_contents[0].role == "user"
    assert third_call_contents[0].parts[0].text == "How does malloc work?"
    assert third_call_contents[1].role == "model"
    assert third_call_contents[1].parts[0].function_call.name == "search_code"
    assert third_call_contents[2].role == "user"
    assert third_call_contents[2].parts[0].function_response.name == "search_code"
    assert third_call_contents[3].role == "model"
    assert third_call_contents[3].parts[0].function_call.name == "inspect_file"
    assert third_call_contents[4].role == "user"
    assert third_call_contents[4].parts[0].function_response.name == "inspect_file"


# ---------------------------------------------------------------------------
# 13. Maximum Iteration Limit
# ---------------------------------------------------------------------------

def test_maximum_iteration_limit_enforced():
    """13. Controller stops and marks FAILED when max_iterations is reached."""
    sdk_call_1 = make_sdk_function_call_response(
        [("search_code", {"query": "step1"}, "c1")]
    )
    sdk_call_2 = make_sdk_function_call_response(
        [("search_code", {"query": "step2"}, "c2")]
    )
    sdk_call_3 = make_sdk_function_call_response(
        [("search_code", {"query": "step3_should_not_execute"}, "c3")]
    )

    controller, mock_sdk, _, _, _ = build_controller_with_mock_sdk(
        [sdk_call_1, sdk_call_2, sdk_call_3],
        max_iterations=2,
    )

    state = controller.run(
        user_query="Loop forever?",
        repository_id="repo-alloc",
    )

    assert state.status == AgentStatus.FAILED
    assert state.iteration == 2
    assert state.final_answer is not None
    assert "maximum iteration limit (2)" in state.final_answer
    # Only 2 tool calls executed (step3 was never executed)
    assert len(state.tool_history) == 2
    assert [h["arguments"]["query"] for h in state.tool_history] == ["step1", "step2"]
    # Exactly 1 initial generate_with_tools + 2 send_function_responses = 3 SDK calls
    assert mock_sdk.models.generate_content.call_count == 3


def test_investigation_completes_at_exact_max_iterations_boundary():
    """Controller completes cleanly if final text arrives right after max_iterations tool rounds."""
    sdk_call_1 = make_sdk_function_call_response(
        [("search_code", {"query": "malloc"}, "c1")]
    )
    sdk_final = make_sdk_text_response("Found malloc at src/alloc.c:42.")

    controller, mock_sdk, _, _, _ = build_controller_with_mock_sdk(
        [sdk_call_1, sdk_final],
        max_iterations=1,
    )

    state = controller.run("Find malloc", "repo-alloc")

    assert state.status == AgentStatus.COMPLETED
    assert state.iteration == 1
    assert state.final_answer == "Found malloc at src/alloc.c:42."
    assert mock_sdk.models.generate_content.call_count == 2


def test_empty_model_response_fails_gracefully():
    """Controller marks investigation FAILED if Gemini returns neither text nor function calls."""
    sdk_empty = make_sdk_text_response("   ")
    controller, _, _, _, _ = build_controller_with_mock_sdk([sdk_empty])

    state = controller.run("Find malloc", "repo-alloc")

    assert state.status == AgentStatus.FAILED
    assert state.final_answer is not None
    assert "empty response" in state.final_answer.lower()


# ---------------------------------------------------------------------------
# 14. Failed Tool Execution Does Not Terminate Investigation
# ---------------------------------------------------------------------------

def test_failed_tool_execution_is_sent_back_and_does_not_terminate():
    """14. Failed tool execution sends structured error back to Gemini so it can recover."""
    sdk_turn_1 = make_sdk_function_call_response(
        [("failing_tool", {"target": "broken.c"}, "call_fail")]
    )
    sdk_turn_2 = make_sdk_function_call_response(
        [("inspect_file", {"path": "src/alloc.c"}, "call_ok")]
    )
    sdk_turn_3 = make_sdk_text_response("Recovered by inspecting src/alloc.c directly.")

    controller, mock_sdk, _, _, _ = build_controller_with_mock_sdk(
        [sdk_turn_1, sdk_turn_2, sdk_turn_3]
    )

    state = controller.run(
        user_query="Analyze allocator",
        repository_id="repo-alloc",
    )

    assert state.status == AgentStatus.COMPLETED
    assert state.iteration == 2
    assert state.final_answer == "Recovered by inspecting src/alloc.c directly."

    # Only the successful tool added to observations
    assert len(state.observations) == 1
    assert state.observations[0]["tool_name"] == "inspect_file"

    # Both failed and successful tools recorded in tool_history
    assert len(state.tool_history) == 2
    assert state.tool_history[0]["tool_name"] == "failing_tool"
    assert state.tool_history[0]["success"] is False
    assert "Cannot parse broken.c" in state.tool_history[0]["error"]
    assert state.tool_history[1]["tool_name"] == "inspect_file"
    assert state.tool_history[1]["success"] is True

    # Verify structured error payload was delivered to Gemini on turn 2
    turn_2_contents = mock_sdk.models.generate_content.call_args_list[1].kwargs["contents"]
    fr_payload = turn_2_contents[2].parts[0].function_response.response
    assert "error" in fr_payload
    assert "Cannot parse broken.c" in fr_payload["error"]


# ---------------------------------------------------------------------------
# 15. Unrecoverable Exceptions Result in FAILED Status
# ---------------------------------------------------------------------------

def test_unrecoverable_exception_sets_failed_status_and_scrubs_secrets():
    """15. Unrecoverable Gemini/runtime exceptions set FAILED and scrub API credentials."""
    secret_key = "AIzaSyVerySecretTestKeyForRedaction987654"
    controller, _, _, _, _ = build_controller_with_mock_sdk(
        [RuntimeError(f"503 Upstream failed using api_key={secret_key}")],
        api_key=secret_key,
    )

    state = controller.run(
        user_query="Explain malloc",
        repository_id="repo-alloc",
    )

    assert state.status == AgentStatus.FAILED
    assert state.final_answer is not None
    assert "GeminiClientError" in state.final_answer
    assert "503 Upstream failed" in state.final_answer
    assert secret_key not in state.final_answer
    assert "[REDACTED_API_KEY]" in state.final_answer


def test_controller_uses_real_gemini_client_interface_and_catches_unexpected_errors():
    """Verify controller invokes GeminiClient.send_function_responses and handles arbitrary errors."""
    reg = create_dummy_registry()
    handler = ToolCallHandler(ToolExecutor(reg))
    mock_gemini = MagicMock(spec=GeminiClient)
    mock_gemini.api_key = "mock-secret"

    resp_1 = GeminiResponse(
        text="",
        model="gemini-3.8-flash",
        function_calls=[FunctionCallRequest(name="search_code", arguments={"query": "x"}, call_id="1")],
        raw_response=make_sdk_function_call_response([("search_code", {"query": "x"}, "1")]),
        prompt="Find x",
    )
    mock_gemini.generate_with_tools.return_value = resp_1
    mock_gemini.send_function_responses.side_effect = GeminiClientError("Network timeout")

    controller = AgentController(mock_gemini, reg, handler)
    state = controller.run("Find x", "repo-1")

    assert state.status == AgentStatus.FAILED
    assert "Network timeout" in (state.final_answer or "")
    mock_gemini.generate_with_tools.assert_called_once()
    mock_gemini.send_function_responses.assert_called_once()


# ---------------------------------------------------------------------------
# 16. Execution Boundary Enforcement
# ---------------------------------------------------------------------------

def test_no_tool_executed_outside_tool_handler_and_tool_executor():
    """16. Unregistered tools or builtins (eval/exec) cannot be executed and go through ToolExecutor."""
    reg = create_dummy_registry()
    executor = ToolExecutor(reg)
    spy_executor = MagicMock(wraps=executor)
    # ToolCallHandler checks isinstance(executor, ToolExecutor), so wrap inside handler via spy on execute
    executor_execute_spy = MagicMock(wraps=executor.execute)
    executor.execute = executor_execute_spy  # type: ignore[method-assign]
    handler = ToolCallHandler(executor)
    spy_handler_calls = MagicMock(wraps=handler.handle_tool_calls)
    handler.handle_tool_calls = spy_handler_calls  # type: ignore[method-assign]

    sdk_turn_1 = make_sdk_function_call_response(
        [("eval", {"__source": "__import__('os').system('echo pwned')"}, "call_evil")]
    )
    sdk_turn_2 = make_sdk_text_response("That tool is not available.")

    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.side_effect = [sdk_turn_1, sdk_turn_2]
    gemini_client = GeminiClient(api_key="mock-key", client=mock_sdk)

    controller = AgentController(gemini_client, reg, handler)
    state = controller.run("Run arbitrary code", "repo-alloc")

    assert state.status == AgentStatus.COMPLETED
    assert state.observations == []
    assert len(state.tool_history) == 1
    assert state.tool_history[0]["tool_name"] == "eval"
    assert state.tool_history[0]["success"] is False
    assert "not found in registry" in state.tool_history[0]["error"]

    # Both ToolCallHandler and ToolExecutor mediated the call
    assert spy_handler_calls.call_count == 1
    assert executor_execute_spy.call_count == 1
    executor_execute_spy.assert_called_once_with(
        tool_name="eval",
        arguments={"__source": "__import__('os').system('echo pwned')"},
    )
