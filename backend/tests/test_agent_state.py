"""Unit tests for the AgentState model and AgentStatus enum."""

import pytest
from pydantic import ValidationError

from app.agent.state import AgentState, AgentStatus


def test_agent_state_creation_with_required_fields():
    """Test creating an AgentState instance with all required information."""
    state = AgentState(
        session_id="session-001",
        repository_id="repo-malloc",
        user_query="How does malloc() allocate memory?",
    )

    assert state.session_id == "session-001"
    assert state.repository_id == "repo-malloc"
    assert state.user_query == "How does malloc() allocate memory?"


def test_default_observations_and_tool_history():
    """Test default values for observations and tool_history and ensure separate instances."""
    state1 = AgentState(
        session_id="session-001",
        repository_id="repo-malloc",
        user_query="Trace malloc execution flow.",
    )
    state2 = AgentState(
        session_id="session-002",
        repository_id="repo-malloc",
        user_query="Trace free execution flow.",
    )

    assert state1.observations == []
    assert state1.tool_history == []
    assert state2.observations == []
    assert state2.tool_history == []

    # Ensure default_factory produces distinct mutable lists per instance
    state1.observations.append("Found malloc in alloc.c")
    state1.tool_history.append({"tool": "find_symbol", "symbol": "malloc"})

    assert len(state1.observations) == 1
    assert len(state1.tool_history) == 1
    assert state2.observations == []
    assert state2.tool_history == []
    assert state1.observations is not state2.observations
    assert state1.tool_history is not state2.tool_history


def test_default_iteration_value():
    """Test that iteration defaults to 0 and increments as expected."""
    state = AgentState(
        session_id="session-001",
        repository_id="repo-malloc",
        user_query="Trace execution.",
    )

    assert state.iteration == 0

    state.iteration += 1
    assert state.iteration == 1


def test_default_status():
    """Test that the initial status defaults to AgentStatus.PENDING."""
    state = AgentState(
        session_id="session-001",
        repository_id="repo-malloc",
        user_query="Analyze memory structures.",
    )

    assert state.status == AgentStatus.PENDING
    assert state.status.value == "PENDING"


def test_updating_status():
    """Test updating the agent status across valid lifecycle transitions."""
    state = AgentState(
        session_id="session-001",
        repository_id="repo-malloc",
        user_query="Analyze memory structures.",
    )

    state.status = AgentStatus.RUNNING
    assert state.status == AgentStatus.RUNNING

    state.status = AgentStatus.COMPLETED
    assert state.status == AgentStatus.COMPLETED

    state.status = AgentStatus.FAILED
    assert state.status == AgentStatus.FAILED


def test_optional_final_answer():
    """Test that final_answer is initially None and can be updated with an answer."""
    state = AgentState(
        session_id="session-001",
        repository_id="repo-malloc",
        user_query="Where is block metadata stored?",
    )

    assert state.final_answer is None

    state.final_answer = "Block metadata is prepended in the header struct at alloc.c:42."
    assert state.final_answer == "Block metadata is prepended in the header struct at alloc.c:42."


def test_pydantic_validation_invalid_types_and_missing_fields():
    """Test that Pydantic enforces schema constraints on missing fields and invalid types."""
    # Missing required fields
    with pytest.raises(ValidationError):
        AgentState(session_id="session-001")  # Missing repository_id and user_query

    # Invalid status value
    with pytest.raises(ValidationError):
        AgentState(
            session_id="session-001",
            repository_id="repo-malloc",
            user_query="Test query",
            status="INVALID_STATUS",  # type: ignore
        )

    # Invalid iteration (negative integer violates ge=0)
    with pytest.raises(ValidationError):
        AgentState(
            session_id="session-001",
            repository_id="repo-malloc",
            user_query="Test query",
            iteration=-1,
        )

    # Invalid non-list for observations
    with pytest.raises(ValidationError):
        AgentState(
            session_id="session-001",
            repository_id="repo-malloc",
            user_query="Test query",
            observations="not-a-list",  # type: ignore
        )

