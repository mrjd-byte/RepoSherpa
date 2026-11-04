"""Tool Registry Module for RepoSherpa.

This module provides data structures and a registry for maintaining the
catalogue of tools available to the RepoSherpa agent.
"""

from collections.abc import Callable
from typing import Any
from pydantic import BaseModel, ConfigDict, Field, field_validator


class Tool(BaseModel):
    """Represents a tool specification in the RepoSherpa system.

    Attributes:
        name: Unique identifier for the tool.
        description: Natural language description explaining what the tool does.
        parameter_schema: JSON Schema or parameter dictionary describing arguments.
        func: Callable Python function implementing the tool logic.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    description: str
    parameter_schema: dict[str, Any] = Field(default_factory=dict)
    func: Callable[..., Any]

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Tool name cannot be empty or whitespace.")
        return trimmed

    @field_validator("func")
    @classmethod
    def validate_func(cls, v: Any) -> Any:
        if not callable(v):
            raise TypeError("Tool func must be a callable.")
        return v


class ToolRegistry:
    """Registry maintaining a catalogue of available tools.

    Provides storage, uniqueness guarantees, and lookup mechanisms for tools.
    Tool execution is decoupled from this catalogue and handled by the executor.
    """

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a new tool in the registry.

        Args:
            tool: Tool instance to register.

        Raises:
            ValueError: If a tool with the same name is already registered.
        """
        if tool.name in self._tools:
            raise ValueError(f"Tool with name '{tool.name}' is already registered.")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        """Retrieve a tool by name, returning None if not found.

        Args:
            name: The unique name of the tool to retrieve.

        Returns:
            The Tool instance if found, or None.
        """
        return self._tools.get(name)

    def get_tool(self, name: str) -> Tool:
        """Retrieve a tool by name, raising KeyError if not found.

        Args:
            name: The unique name of the tool to retrieve.

        Returns:
            The Tool instance.

        Raises:
            KeyError: If no tool with the given name is registered.
        """
        if name not in self._tools:
            raise KeyError(f"Tool with name '{name}' not found in registry.")
        return self._tools[name]

    def list_tools(self) -> list[Tool]:
        """Return a list of all registered Tool instances."""
        return list(self._tools.values())

    def list_tool_names(self) -> list[str]:
        """Return a list of names of all registered tools."""
        return list(self._tools.keys())

    def __contains__(self, name: str) -> bool:
        """Check if a tool with the given name is registered."""
        return name in self._tools

    def __len__(self) -> int:
        """Return the count of registered tools."""
        return len(self._tools)

