"""Agent State Module for RepoSherpa.

This module defines the data structures and schemas representing the
agent's internal execution state, investigation goals, observations, and
step-by-step history throughout a codebase inquiry.
"""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    """Investigation status values for the agent execution lifecycle."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class AgentState(BaseModel):
    """Represents the complete internal state of an agent during a codebase investigation.

    Attributes:
        session_id: Unique identifier for the investigation session.
        repository_id: Identifier of the repository being investigated.
        user_query: Original question asked by the user.
        observations: Findings and data returned by executed tools.
        tool_history: Record of tool executions performed during the inquiry.
        iteration: Current agent-loop step iteration counter, initialized to 0.
        status: Lifecycle status of the investigation.
        final_answer: Synthesized response to the user query, initialized to None.
    """

    session_id: str
    repository_id: str
    user_query: str
    observations: list[Any] = Field(default_factory=list)
    tool_history: list[Any] = Field(default_factory=list)
    iteration: int = Field(default=0, ge=0)
    status: AgentStatus = Field(default=AgentStatus.PENDING)
    final_answer: str | None = Field(default=None)
