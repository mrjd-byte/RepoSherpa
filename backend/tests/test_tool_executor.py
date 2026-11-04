"""Unit tests for the ToolExecutor component."""

import pytest

from app.tools.executor import ToolExecutionResult, ToolExecutor
from app.tools.registry import Tool, ToolRegistry


def add_fn(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


def greet_fn(name: str, uppercase: bool = False) -> str:
    """Format a greeting string."""
    msg = f"Hello, {name}!"
    return msg.upper() if uppercase else msg


def fail_fn(reason: str) -> None:
    """Raise a runtime error."""
    raise RuntimeError(f"Tool failure: {reason}")


def test_successful_execution_of_registered_tool():
    """Test executing a registered tool with valid arguments."""
    registry = ToolRegistry()
    registry.register(
        Tool(
            name="add",
            description="Adds two integers.",
            func=add_fn,
        )
    )

    executor = ToolExecutor(registry)
    result = executor.execute("add", {"a": 2, "b": 3})

    assert isinstance(result, ToolExecutionResult)
    assert result.tool_name == "add"
    assert result.success is True
    assert result.output == 5
    assert result.error is None


def test_correct_arguments_passed_to_callable():
    """Test that arguments and default parameter values are correctly passed."""
    registry = ToolRegistry()
    registry.register(
        Tool(
            name="greet",
            description="Greets a user with optional uppercase formatting.",
            func=greet_fn,
        )
    )

    executor = ToolExecutor(registry)

    # With optional parameter specified
    result_upper = executor.execute("greet", {"name": "Alice", "uppercase": True})
    assert result_upper.success is True
    assert result_upper.output == "HELLO, ALICE!"

    # Relying on default parameter
    result_default = executor.execute("greet", {"name": "Bob"})
    assert result_default.success is True
    assert result_default.output == "Hello, Bob!"


def test_unknown_tool_rejection():
    """Test that requesting an unknown tool fails without execution."""
    registry = ToolRegistry()
    executor = ToolExecutor(registry)

    result = executor.execute("nonexistent_tool", {"param": 123})

    assert result.success is False
    assert result.output is None
    assert "Tool 'nonexistent_tool' not found in registry." in (result.error or "")


def test_missing_required_argument_rejection():
    """Test that missing required arguments are rejected before invocation."""
    invoked = False

    def tracked_add(a: int, b: int) -> int:
        nonlocal invoked
        invoked = True
        return a + b

    registry = ToolRegistry()
    registry.register(
        Tool(
            name="add_tracked",
            description="Tracked addition",
            func=tracked_add,
        )
    )

    executor = ToolExecutor(registry)
    result = executor.execute("add_tracked", {"a": 5})

    assert result.success is False
    assert result.output is None
    assert "Missing required argument(s): b." in (result.error or "")
    assert not invoked


def test_unexpected_argument_rejection():
    """Test that passing unexpected arguments is rejected before invocation."""
    invoked = False

    def tracked_add(a: int, b: int) -> int:
        nonlocal invoked
        invoked = True
        return a + b

    registry = ToolRegistry()
    registry.register(
        Tool(
            name="add_tracked",
            description="Tracked addition",
            func=tracked_add,
        )
    )

    executor = ToolExecutor(registry)
    result = executor.execute("add_tracked", {"a": 5, "b": 10, "extra": "invalid"})

    assert result.success is False
    assert result.output is None
    assert "Unexpected argument(s): extra." in (result.error or "")
    assert not invoked


def test_invalid_arguments_type_rejection():
    """Test that non-dictionary arguments are rejected without invoking the callable."""
    invoked = False

    def probe_fn(value: str) -> str:
        nonlocal invoked
        invoked = True
        return value

    registry = ToolRegistry()
    registry.register(
        Tool(
            name="probe",
            description="Probing function",
            func=probe_fn,
        )
    )

    executor = ToolExecutor(registry)

    for invalid_args in ["string_payload", [1, 2, 3], 42, None]:
        result = executor.execute("probe", invalid_args)
        assert result.success is False
        assert result.output is None
        assert "Arguments must be a dictionary" in (result.error or "")

    assert not invoked


def test_callable_execution_errors_are_captured():
    """Test that runtime exceptions inside the callable are safely caught and encapsulated."""
    registry = ToolRegistry()
    registry.register(
        Tool(
            name="fail_tool",
            description="Tool that intentionally fails.",
            func=fail_fn,
        )
    )

    executor = ToolExecutor(registry)
    result = executor.execute("fail_tool", {"reason": "Out of memory simulation"})

    assert result.success is False
    assert result.output is None
    assert "Execution error in tool 'fail_tool': Tool failure: Out of memory simulation" in (
        result.error or ""
    )


def test_registry_remains_unchanged_after_execution():
    """Test that executing tools leaves the registry state and contents unaltered."""
    registry = ToolRegistry()
    tool_a = Tool(name="tool_a", description="Tool A", func=add_fn)
    tool_b = Tool(name="tool_b", description="Tool B", func=greet_fn)

    registry.register(tool_a)
    registry.register(tool_b)

    executor = ToolExecutor(registry)

    initial_count = len(registry)
    initial_tools = registry.list_tools()
    initial_names = registry.list_tool_names()

    # Perform varied executions: successful, failed, invalid, unknown
    _ = executor.execute("tool_a", {"a": 1, "b": 2})
    _ = executor.execute("tool_b", {"name": "Test"})
    _ = executor.execute("tool_a", {"missing_b": 1})
    _ = executor.execute("unknown_tool", {})

    assert len(registry) == initial_count
    assert registry.list_tools() == initial_tools
    assert registry.list_tool_names() == initial_names


def test_unregistered_functions_cannot_be_executed():
    """Test that arbitrary functions outside the registry cannot be invoked."""
    called = False

    def secret_system_fn():
        nonlocal called
        called = True
        return "accessed_secret"

    registry = ToolRegistry()
    executor = ToolExecutor(registry)

    # Attempting to execute unregistered function name
    result = executor.execute("secret_system_fn", {})
    assert result.success is False
    assert result.output is None
    assert "not found in registry" in (result.error or "")
    assert not called

