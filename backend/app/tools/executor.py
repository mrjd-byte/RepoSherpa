"""Tool Executor Module for RepoSherpa.

This module provides the execution engine for safely dispatching, validating,
and invoking registered tools from a ToolRegistry instance without risking
application-level crashes.
"""

import inspect
from typing import Any
from pydantic import BaseModel, ConfigDict, Field

from app.tools.registry import Tool, ToolRegistry


class ToolExecutionResult(BaseModel):
    """Encapsulates the structured result of a tool execution attempt.

    Attributes:
        tool_name: Name of the tool attempted or executed.
        success: True if the tool executed without errors, False otherwise.
        output: Result value returned by the tool callable on success.
        error: Descriptive error message explaining the failure reason.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    tool_name: str
    success: bool
    output: Any = Field(default=None)
    error: str | None = Field(default=None)


class ToolExecutor:
    """Executes registered tools after validating arguments against callable signatures.

    The executor is decoupled from the ToolRegistry catalogue, accepting a registry
    instance and acting as the runtime execution and error-handling boundary.
    """

    def __init__(self, registry: ToolRegistry) -> None:
        """Initialize the ToolExecutor with a tool registry.

        Args:
            registry: ToolRegistry instance containing registered tools.
        """
        self.registry = registry

    def execute(self, tool_name: str, arguments: Any) -> ToolExecutionResult:
        """Validate and execute a tool by name with the provided arguments.

        Args:
            tool_name: Name of the tool to execute.
            arguments: Dictionary of arguments to pass to the tool callable.

        Returns:
            ToolExecutionResult detailing execution success, output, or error.
        """
        # 1. Validate argument container type
        if not isinstance(arguments, dict):
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Arguments must be a dictionary, got {type(arguments).__name__}.",
            )

        # 2. Retrieve tool from registry
        tool = self.registry.get(tool_name)
        if tool is None:
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Tool '{tool_name}' not found in registry.",
            )

        # 3. Validate arguments against callable Python signature
        try:
            sig = inspect.signature(tool.func)
            allowed_params: set[str] = set()
            required_params: set[str] = set()
            has_var_keyword = False

            for param_name, param in sig.parameters.items():
                if param.kind in (
                    inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    inspect.Parameter.KEYWORD_ONLY,
                ):
                    allowed_params.add(param_name)
                    if param.default is inspect.Parameter.empty:
                        required_params.add(param_name)
                elif param.kind == inspect.Parameter.VAR_KEYWORD:
                    has_var_keyword = True

            # Check for missing required arguments
            missing = required_params - set(arguments.keys())
            if missing:
                return ToolExecutionResult(
                    tool_name=tool_name,
                    success=False,
                    output=None,
                    error=f"Missing required argument(s): {', '.join(sorted(missing))}.",
                )

            # Check for unexpected arguments if the callable does not accept **kwargs
            if not has_var_keyword:
                unexpected = set(arguments.keys()) - allowed_params
                if unexpected:
                    return ToolExecutionResult(
                        tool_name=tool_name,
                        success=False,
                        output=None,
                        error=f"Unexpected argument(s): {', '.join(sorted(unexpected))}.",
                    )

            # Bind to ensure arguments match parameters
            sig.bind(**arguments)

        except TypeError as exc:
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Signature binding error: {exc}",
            )
        except Exception as exc:
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Signature validation error: {exc}",
            )

        # 4. Invoke the callable within an isolated error boundary
        try:
            output = tool.func(**arguments)
            return ToolExecutionResult(
                tool_name=tool_name,
                success=True,
                output=output,
                error=None,
            )
        except Exception as exc:
            return ToolExecutionResult(
                tool_name=tool_name,
                success=False,
                output=None,
                error=f"Execution error in tool '{tool_name}': {exc}",
            )

