"""Agent Controller Module for RepoSherpa.

This module implements the AgentController, which coordinates the investigation
lifecycle and execution loop across AgentState, GeminiClient, ToolRegistry, and
ToolCallHandler without directly performing API calls or executing tool callables.
"""

from collections.abc import Sequence
import uuid

from app.agent.state import AgentState, AgentStatus
from app.agent.tool_handler import ToolCallHandler, safe_json_serialize, sanitize_string
from app.llm.client import (
    FunctionCallRequest,
    FunctionResponseData,
    GeminiClient,
    GeminiResponse,
)
from app.tools.registry import ToolRegistry

DEFAULT_MAX_ITERATIONS = 10


class AgentController:
    """Coordinates RepoSherpa's multi-turn agent investigation lifecycle.

    Responsibilities:
    - Initialize and maintain AgentState for an investigation session.
    - Dispatch the user query and registered tool declarations to GeminiClient.
    - Route any model-requested function calls sequentially through ToolCallHandler.
    - Record observations, tool execution history, and iteration counts in AgentState.
    - Return tool execution outcomes to Gemini via its multi-turn interface while
      preserving the original model turn and conversation history.
    - Enforce termination criteria (final text response, max iterations, or fatal errors).
    """

    def __init__(
        self,
        gemini_client: GeminiClient,
        tool_registry: ToolRegistry,
        tool_handler: ToolCallHandler,
        max_iterations: int = DEFAULT_MAX_ITERATIONS,
    ) -> None:
        """Initialize AgentController with dependency-injected components.

        Args:
            gemini_client: Configured GeminiClient instance for LLM communication.
            tool_registry: ToolRegistry containing tools available to the agent.
            tool_handler: ToolCallHandler wrapping ToolExecutor for safe dispatch.
            max_iterations: Maximum number of function-calling rounds allowed per run.

        Raises:
            TypeError: If any required dependency does not provide the expected interface.
            ValueError: If max_iterations is not a positive integer.
        """
        if (
            gemini_client is None
            or not callable(getattr(gemini_client, "generate_with_tools", None))
            or not callable(getattr(gemini_client, "send_function_responses", None))
        ):
            raise TypeError(
                "gemini_client must implement generate_with_tools and send_function_responses."
            )

        if tool_registry is None or not callable(getattr(tool_registry, "list_tools", None)):
            raise TypeError("tool_registry must implement list_tools.")

        if tool_handler is None or not callable(getattr(tool_handler, "handle_tool_calls", None)):
            raise TypeError("tool_handler must implement handle_tool_calls.")

        if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
            raise ValueError("max_iterations must be a positive integer.")

        self.gemini_client = gemini_client
        self.tool_registry = tool_registry
        self.tool_handler = tool_handler
        self.max_iterations = max_iterations

    def create_initial_state(
        self,
        user_query: str,
        repository_id: str,
        session_id: str | None = None,
    ) -> AgentState:
        """Create a validated initial AgentState for a new investigation.

        Args:
            user_query: Question or investigation goal supplied by the user.
            repository_id: Identifier of the target repository.
            session_id: Optional explicit session identifier; auto-generated if omitted.

        Returns:
            Newly initialized AgentState with PENDING status.

        Raises:
            ValueError: If user_query or repository_id is empty/whitespace.
        """
        if not isinstance(user_query, str) or not user_query.strip():
            raise ValueError("user_query cannot be empty or whitespace.")
        if not isinstance(repository_id, str) or not repository_id.strip():
            raise ValueError("repository_id cannot be empty or whitespace.")

        resolved_session_id = (
            session_id.strip()
            if isinstance(session_id, str) and session_id.strip()
            else str(uuid.uuid4())
        )

        return AgentState(
            session_id=resolved_session_id,
            repository_id=repository_id.strip(),
            user_query=user_query.strip(),
            status=AgentStatus.PENDING,
        )

    def run(
        self,
        user_query: str,
        repository_id: str,
        session_id: str | None = None,
    ) -> AgentState:
        """Execute the synchronous agent investigation loop until termination.

        Args:
            user_query: Developer question about the repository.
            repository_id: Identifier of the repository being investigated.
            session_id: Optional session identifier.

        Returns:
            Final AgentState reflecting COMPLETED or FAILED outcome, observations,
            tool_history, iteration count, and final_answer.
        """
        state = self.create_initial_state(
            user_query=user_query,
            repository_id=repository_id,
            session_id=session_id,
        )
        state.status = AgentStatus.RUNNING

        try:
            response: GeminiResponse = self.gemini_client.generate_with_tools(
                prompt=state.user_query,
                tools=self.tool_registry,
            )

            while response.has_function_calls:
                if state.iteration >= self.max_iterations:
                    state.status = AgentStatus.FAILED
                    state.final_answer = (
                        f"Investigation stopped: maximum iteration limit ({self.max_iterations}) "
                        "reached before Gemini produced a final answer."
                    )
                    return state

                function_responses = self.tool_handler.handle_tool_calls(
                    response.function_calls
                )
                self._record_tool_round(
                    state=state,
                    call_requests=response.function_calls,
                    function_responses=function_responses,
                )

                response = self.gemini_client.send_function_responses(
                    previous_response=response,
                    function_responses=function_responses,
                    tools=self.tool_registry,
                    original_prompt=state.user_query,
                )

            if response.text and response.text.strip():
                state.final_answer = response.text
                state.status = AgentStatus.COMPLETED
            else:
                state.status = AgentStatus.FAILED
                state.final_answer = (
                    "Investigation failed: Gemini returned an empty response with no text "
                    "and no function calls."
                )
            return state

        except Exception as exc:
            state.status = AgentStatus.FAILED
            state.final_answer = self._format_safe_error(exc)
            return state

    def _record_tool_round(
        self,
        state: AgentState,
        call_requests: Sequence[FunctionCallRequest],
        function_responses: Sequence[FunctionResponseData],
    ) -> None:
        """Update AgentState iteration, observations, and tool_history for a tool round."""
        if len(call_requests) != len(function_responses):
            raise RuntimeError(
                f"Mismatched tool response count: expected {len(call_requests)}, "
                f"got {len(function_responses)}."
            )

        state.iteration += 1
        current_iteration = state.iteration

        for req, fr in zip(call_requests, function_responses):
            exec_result = fr.execution_result
            success = (
                bool(exec_result.success)
                if exec_result is not None
                else ("error" not in fr.response)
            )
            sanitized_args = safe_json_serialize(req.arguments)

            if success:
                output_val = fr.response.get("output")
                state.observations.append(
                    {
                        "iteration": current_iteration,
                        "tool_name": req.name,
                        "output": output_val,
                    }
                )
                state.tool_history.append(
                    {
                        "iteration": current_iteration,
                        "tool_name": req.name,
                        "arguments": sanitized_args,
                        "call_id": req.call_id,
                        "success": True,
                        "result": output_val,
                        "error": None,
                    }
                )
            else:
                error_val = fr.response.get("error") or (
                    sanitize_string(str(exec_result.error))
                    if exec_result is not None and exec_result.error
                    else "Tool execution failed."
                )
                state.tool_history.append(
                    {
                        "iteration": current_iteration,
                        "tool_name": req.name,
                        "arguments": sanitized_args,
                        "call_id": req.call_id,
                        "success": False,
                        "result": None,
                        "error": error_val,
                    }
                )

    def _format_safe_error(self, exc: Exception) -> str:
        """Format an exception message without exposing API keys or secrets."""
        message = sanitize_string(str(exc))
        client_api_key = getattr(self.gemini_client, "api_key", None)
        if isinstance(client_api_key, str) and len(client_api_key.strip()) > 4:
            message = message.replace(client_api_key.strip(), "[REDACTED_API_KEY]")
        return f"Investigation failed due to an unrecoverable error: {type(exc).__name__}: {message}"
