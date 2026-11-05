"""Demonstration of Gemini Function Calling connected to ToolExecutor.

This script demonstrates the complete offline mocked round-trip:
1. A simulated Gemini response containing a function call: add(a=10, b=20).
2. ToolCallHandler receives the request and delegates to ToolExecutor.
3. ToolExecutor validates arguments against signature and executes the registered callable.
4. ToolCallHandler packages the output into a JSON-compatible FunctionResponseData.
5. GeminiClient formats the multi-turn context (prompt + model turn + function response)
   and submits it to the SDK client (mocked offline).
6. Gemini synthesizes the final explanation.

NOTE: This is an offline demonstration using mocked SDK responses.
It does NOT make real API calls and does NOT require GEMINI_API_KEY.
"""

from unittest.mock import MagicMock
from google.genai import types

from app.agent.tool_handler import ToolCallHandler
from app.llm.client import (
    FunctionCallRequest,
    FunctionResponseData,
    GeminiClient,
    GeminiResponse,
)
from app.tools.executor import ToolExecutor
from app.tools.registry import Tool, ToolRegistry


def add(a: int, b: int) -> int:
    """Add two integers together."""
    return a + b


def run_demonstration() -> None:
    print("=" * 70)
    print("RepoSherpa — Phase 1, Stage B: ToolCallHandler Round-Trip Demonstration")
    print("=" * 70)

    # Step 1: Register tool
    print("\n[Step 1] Registering tool 'add' in ToolRegistry...")
    registry = ToolRegistry()
    add_tool = Tool(
        name="add",
        description="Add two integers together.",
        parameter_schema={
            "type": "object",
            "properties": {
                "a": {"type": "integer", "description": "First integer."},
                "b": {"type": "integer", "description": "Second integer."},
            },
            "required": ["a", "b"],
        },
        func=add,
    )
    registry.register(add_tool)
    print(f" -> Tool registered: {add_tool.name} (func={add_tool.func.__name__})")

    # Step 2: Set up Executor and Handler
    print("\n[Step 2] Initializing ToolExecutor and ToolCallHandler...")
    executor = ToolExecutor(registry)
    handler = ToolCallHandler(executor)
    print(" -> ToolCallHandler initialized with injected ToolExecutor.")

    # Step 3: Simulate Gemini initial response with function call
    print("\n[Step 3] Simulating Gemini initial response with function call: add(a=10, b=20)...")
    prompt = "What is 10 plus 20?"
    mock_fc = types.FunctionCall(
        name="add",
        args={"a": 10, "b": 20},
        id="call_mock_add_001",
    )
    model_turn_content = types.Content(
        role="model",
        parts=[types.Part(function_call=mock_fc)],
    )
    mock_initial_sdk_response = types.GenerateContentResponse(
        candidates=[types.Candidate(content=model_turn_content)]
    )

    initial_response = GeminiResponse(
        text="",
        model="gemini-3.8-flash",
        function_calls=[
            FunctionCallRequest(
                name="add",
                arguments={"a": 10, "b": 20},
                call_id="call_mock_add_001",
            )
        ],
        raw_response=mock_initial_sdk_response,
        prompt=prompt,
    )
    print(f" -> Model requested: {initial_response.function_calls[0].name}({initial_response.function_calls[0].arguments})")
    print(f" -> Function Call ID: {initial_response.function_calls[0].call_id}")

    # Step 4: Handle tool call via ToolCallHandler -> ToolExecutor
    print("\n[Step 4] ToolCallHandler executing tool via ToolExecutor...")
    call_req = initial_response.function_calls[0]
    response_data: FunctionResponseData = handler.handle_tool_call(call_req)

    print(f" -> Execution success: {response_data.execution_result.success}")
    print(f" -> Callable output: {response_data.execution_result.output}")
    print(f" -> JSON function response payload: {response_data.response}")

    # Step 5: Send follow-up turn to GeminiClient
    print("\n[Step 5] Assembling follow-up conversation turn and sending to GeminiClient...")
    mock_sdk = MagicMock()
    mock_final_sdk_resp = MagicMock()
    mock_final_sdk_resp.text = "The sum of 10 and 20 is 30."
    mock_final_sdk_resp.function_calls = None
    mock_final_sdk_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_final_sdk_resp

    client = GeminiClient(api_key="mock-api-key", client=mock_sdk)
    followup_response = client.send_function_responses(
        previous_response=initial_response,
        function_responses=[response_data],
        tools=registry,
    )

    # Inspect what the SDK client received
    call_args = mock_sdk.models.generate_content.call_args
    sent_contents = call_args.kwargs["contents"]
    sent_config = call_args.kwargs["config"]

    print(" -> Multi-turn conversation structure sent to SDK:")
    print(f"    Turn 1 (user): '{sent_contents[0].parts[0].text}'")
    print(f"    Turn 2 (model): FunctionCall '{sent_contents[1].parts[0].function_call.name}'")
    print(f"    Turn 3 (user): FunctionResponse '{sent_contents[2].parts[0].function_response.name}' -> {sent_contents[2].parts[0].function_response.response}")
    print(f" -> Automatic function calling disabled: {sent_config.automatic_function_calling.disable}")
    print(f" -> Tool declarations retained: {len(sent_config.tools[0].function_declarations)}")

    # Step 6: Final response
    print("\n[Step 6] Gemini synthesized final response:")
    print(f" -> Response text: '{followup_response.text}'")
    print(f" -> Has further tool calls: {followup_response.has_function_calls}")
    print("\n" + "=" * 70)
    print("Demonstration successfully completed! (Offline / Mocked SDK)")
    print("=" * 70)


if __name__ == "__main__":
    run_demonstration()

