"""Unit tests for Tool and ToolRegistry."""

import pytest
from pydantic import ValidationError

from app.tools.registry import Tool, ToolRegistry


def dummy_fn_one():
    return "result_one"


def dummy_fn_two(x: int):
    return x * 2


def test_register_tool():
    """Test registering a valid tool in the registry."""
    registry = ToolRegistry()
    tool = Tool(
        name="dummy_tool",
        description="A dummy test tool.",
        parameter_schema={"type": "object", "properties": {}},
        func=dummy_fn_one,
    )

    registry.register(tool)

    assert len(registry) == 1
    assert "dummy_tool" in registry


def test_retrieve_registered_tool_by_name():
    """Test retrieving a registered tool by its name."""
    registry = ToolRegistry()
    tool = Tool(
        name="multiplier",
        description="Multiplies a number by two.",
        parameter_schema={
            "type": "object",
            "properties": {"x": {"type": "integer"}},
            "required": ["x"],
        },
        func=dummy_fn_two,
    )

    registry.register(tool)

    retrieved_via_get = registry.get("multiplier")
    assert retrieved_via_get is not None
    assert retrieved_via_get.name == "multiplier"
    assert retrieved_via_get.description == "Multiplies a number by two."
    assert retrieved_via_get.func is dummy_fn_two

    retrieved_via_get_tool = registry.get_tool("multiplier")
    assert retrieved_via_get_tool.name == "multiplier"
    assert retrieved_via_get_tool is tool


def test_list_registered_tools():
    """Test listing all tools and tool names in the registry."""
    registry = ToolRegistry()
    tool1 = Tool(
        name="tool_a",
        description="Tool A description",
        func=dummy_fn_one,
    )
    tool2 = Tool(
        name="tool_b",
        description="Tool B description",
        func=dummy_fn_two,
    )

    registry.register(tool1)
    registry.register(tool2)

    tools = registry.list_tools()
    assert len(tools) == 2
    assert tool1 in tools
    assert tool2 in tools

    names = registry.list_tool_names()
    assert names == ["tool_a", "tool_b"]


def test_reject_duplicate_tool_names():
    """Test that attempting to register a duplicate tool name raises ValueError."""
    registry = ToolRegistry()
    tool1 = Tool(
        name="duplicate_tool",
        description="First registration",
        func=dummy_fn_one,
    )
    tool2 = Tool(
        name="duplicate_tool",
        description="Second registration with same name",
        func=dummy_fn_two,
    )

    registry.register(tool1)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(tool2)

    assert len(registry) == 1
    assert registry.get("duplicate_tool") is tool1


def test_handling_retrieval_of_nonexistent_tool():
    """Test handling retrieval of a nonexistent tool via get and get_tool."""
    registry = ToolRegistry()

    # get returns None for missing tool
    assert registry.get("unknown_tool") is None

    # get_tool raises KeyError for missing tool
    with pytest.raises(KeyError, match="unknown_tool"):
        registry.get_tool("unknown_tool")


def test_registry_does_not_execute_callable():
    """Test that registering, retrieving, and listing tools does NOT execute the callable."""
    executed = False

    def tracked_fn():
        nonlocal executed
        executed = True
        return "executed"

    tool = Tool(
        name="side_effect_probe",
        description="Tool to verify non-execution by registry.",
        func=tracked_fn,
    )

    registry = ToolRegistry()

    # Registration must not execute callable
    registry.register(tool)
    assert not executed

    # Lookup via get must not execute callable
    retrieved = registry.get("side_effect_probe")
    assert not executed
    assert retrieved is not None

    # Lookup via get_tool must not execute callable
    _ = registry.get_tool("side_effect_probe")
    assert not executed

    # Listing must not execute callable
    _ = registry.list_tools()
    assert not executed

    # Final check: the callable remains untouched
    assert executed is False


def test_tool_validation():
    """Test validation constraints on the Tool model."""
    # Non-callable func raises ValidationError
    with pytest.raises(ValidationError):
        Tool(
            name="invalid_tool",
            description="Tool with string instead of callable",
            func="not_a_callable",  # type: ignore
        )

    # Empty or whitespace name raises ValidationError
    with pytest.raises(ValidationError):
        Tool(
            name="   ",
            description="Tool with blank name",
            func=dummy_fn_one,
        )

