"""Unit tests for Gemini function calling interface and manual execution boundary."""

from unittest.mock import MagicMock
import pytest
from google.genai import types
from pydantic import ValidationError

from app.llm.client import (
    FunctionCallRequest,
    GeminiClient,
    GeminiClientError,
    GeminiResponse,
    convert_tool_to_gemini_declaration,
)
from app.tools.registry import Tool, ToolRegistry


def dummy_search_code(query: str, max_results: int = 10) -> list[str]:
    """Search source code files."""
    return [f"match for {query}"]


def dummy_inspect_file(path: str) -> str:
    """Inspect file contents."""
    return f"content of {path}"


def create_sample_search_tool() -> Tool:
    """Helper to create a sample search tool."""
    return Tool(
        name="search_code",
        description="Search repository code for matching patterns or symbols.",
        parameter_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The search term."},
                "max_results": {"type": "integer", "description": "Maximum results to return."},
            },
            "required": ["query"],
        },
        func=dummy_search_code,
    )


def create_sample_inspect_tool() -> Tool:
    """Helper to create a sample file inspection tool."""
    return Tool(
        name="inspect_file",
        description="Inspect the contents of a specific source code file.",
        parameter_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Repository-relative file path."}
            },
            "required": ["path"],
        },
        func=dummy_inspect_file,
    )


def test_registered_tools_converted_to_gemini_declarations():
    """Test converting a registered Tool into a Google Gen AI FunctionDeclaration."""
    tool = create_sample_search_tool()
    declaration = convert_tool_to_gemini_declaration(tool)

    assert isinstance(declaration, types.FunctionDeclaration)
    assert declaration.name == "search_code"
    assert declaration.description == "Search repository code for matching patterns or symbols."
    assert declaration.parameters_json_schema == tool.parameter_schema


def test_tool_names_and_descriptions_preserved():
    """Test that tool names and descriptions are accurately preserved in declarations."""
    tool1 = create_sample_search_tool()
    tool2 = create_sample_inspect_tool()

    decl1 = convert_tool_to_gemini_declaration(tool1)
    decl2 = convert_tool_to_gemini_declaration(tool2)

    assert decl1.name == "search_code"
    assert "Search repository code" in (decl1.description or "")
    assert decl2.name == "inspect_file"
    assert "Inspect the contents" in (decl2.description or "")


def test_parameter_schemas_preserved():
    """Test that parameter schemas (properties, types, required fields) are preserved intact."""
    tool = create_sample_search_tool()
    decl = convert_tool_to_gemini_declaration(tool)

    schema = decl.parameters_json_schema
    assert schema["type"] == "object"
    assert "query" in schema["properties"]
    assert schema["properties"]["query"]["type"] == "string"
    assert schema["required"] == ["query"]


def test_python_callable_never_sent_to_gemini():
    """CRITICAL: Test that the Python callable is never exposed or sent to Gemini."""
    tool = create_sample_search_tool()
    decl = convert_tool_to_gemini_declaration(tool)

    # FunctionDeclaration has no 'func' attribute or callable reference
    assert not hasattr(decl, "func")
    assert decl.model_dump().get("func") is None

    # Check SDK invocation payloads
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = MagicMock(text="Find results", function_calls=None, candidates=[])
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    client.generate_with_tools("Find malloc", [tool])

    call_args = mock_sdk.models.generate_content.call_args
    assert call_args is not None
    config = call_args.kwargs.get("config")
    assert config is not None
    tool_declarations = config.tools[0].function_declarations
    assert len(tool_declarations) == 1
    # Verify no callable is attached anywhere in the tool declarations
    assert not hasattr(tool_declarations[0], "func")


def test_gemini_text_only_response_normalized():
    """Test that text-only responses with no function calls are normalized correctly."""
    mock_sdk = MagicMock()
    mock_resp = MagicMock()
    mock_resp.text = "In this repository, malloc is implemented in alloc.c."
    mock_resp.function_calls = None
    mock_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_with_tools("Explain malloc", [create_sample_search_tool()])

    assert isinstance(result, GeminiResponse)
    assert result.text == "In this repository, malloc is implemented in alloc.c."
    assert result.function_calls == []
    assert result.has_function_calls is False
    assert result.model == client.model


def test_gemini_function_call_response_normalized():
    """Test that a single function-call request from Gemini is normalized into FunctionCallRequest."""
    mock_sdk = MagicMock()
    mock_fc = types.FunctionCall(
        name="search_code",
        args={"query": "malloc_internal"},
        id="call_gemini_001",
    )
    mock_resp = MagicMock()
    mock_resp.text = None
    mock_resp.function_calls = [mock_fc]
    mock_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_with_tools("Find malloc implementation", [create_sample_search_tool()])

    assert isinstance(result, GeminiResponse)
    assert result.has_function_calls is True
    assert len(result.function_calls) == 1

    call_req = result.function_calls[0]
    assert isinstance(call_req, FunctionCallRequest)
    assert call_req.name == "search_code"
    assert call_req.arguments == {"query": "malloc_internal"}
    assert call_req.call_id == "call_gemini_001"


def test_multiple_function_calls_handled():
    """Test that parallel or multiple function calls returned by Gemini are preserved in order."""
    mock_sdk = MagicMock()
    mock_fc1 = types.FunctionCall(
        name="search_code",
        args={"query": "malloc"},
        id="call_001",
    )
    mock_fc2 = types.FunctionCall(
        name="inspect_file",
        args={"path": "src/alloc.c"},
        id="call_002",
    )
    mock_resp = MagicMock()
    mock_resp.text = None
    mock_resp.function_calls = [mock_fc1, mock_fc2]
    mock_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_resp

    tools = [create_sample_search_tool(), create_sample_inspect_tool()]
    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_with_tools("Investigate malloc", tools)

    assert len(result.function_calls) == 2
    assert result.function_calls[0].name == "search_code"
    assert result.function_calls[0].arguments == {"query": "malloc"}
    assert result.function_calls[0].call_id == "call_001"

    assert result.function_calls[1].name == "inspect_file"
    assert result.function_calls[1].arguments == {"path": "src/alloc.c"}
    assert result.function_calls[1].call_id == "call_002"


def test_function_call_arguments_represented_as_dict():
    """Test that function-call arguments are strictly represented as Python dictionaries."""
    mock_sdk = MagicMock()
    mock_fc = types.FunctionCall(
        name="search_code",
        args={"query": "realloc", "max_results": 5},
    )
    mock_resp = MagicMock()
    mock_resp.text = None
    mock_resp.function_calls = [mock_fc]
    mock_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_with_tools("Investigate realloc", [create_sample_search_tool()])

    assert isinstance(result.function_calls[0].arguments, dict)
    assert result.function_calls[0].arguments == {"query": "realloc", "max_results": 5}


def test_missing_or_invalid_tool_schemas_handled_clearly():
    """Test that tools with missing, empty, or invalid schemas are rejected with clear errors."""
    # Empty parameter_schema dictionary
    tool_empty_schema = Tool(
        name="broken_tool_1",
        description="Missing schema",
        parameter_schema={},
        func=dummy_search_code,
    )
    with pytest.raises(ValueError, match="empty or missing parameter schema"):
        convert_tool_to_gemini_declaration(tool_empty_schema)

    # Missing 'type' in schema
    tool_no_type = Tool(
        name="broken_tool_2",
        description="No type",
        parameter_schema={"properties": {"x": {"type": "string"}}},
        func=dummy_search_code,
    )
    with pytest.raises(ValueError, match="must explicitly specify a 'type'"):
        convert_tool_to_gemini_declaration(tool_no_type)

    # Blank description
    tool_blank_desc = Tool(
        name="broken_tool_3",
        description="   ",
        parameter_schema={"type": "object"},
        func=dummy_search_code,
    )
    with pytest.raises(ValueError, match="has no description"):
        convert_tool_to_gemini_declaration(tool_blank_desc)


def test_sdk_api_errors_surfaced_appropriately():
    """Test that Gemini API communication errors are surfaced in GeminiClientError."""
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.side_effect = RuntimeError("503 Service Unavailable")

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    tools = [create_sample_search_tool()]

    with pytest.raises(GeminiClientError) as exc_info:
        client.generate_with_tools("Find malloc", tools)

    assert "503 Service Unavailable" in str(exc_info.value)
    assert client.model in str(exc_info.value)


def test_no_python_callable_executed_when_gemini_returns_function_call():
    """CRITICAL: Ensure that returning a function call does NOT invoke the tool callable."""
    executed = False

    def side_effect_probe(query: str) -> str:
        nonlocal executed
        executed = True
        return "Executed probe"

    tool = Tool(
        name="probe_tool",
        description="Probe to verify manual execution boundary.",
        parameter_schema={"type": "object", "properties": {"query": {"type": "string"}}},
        func=side_effect_probe,
    )

    mock_sdk = MagicMock()
    mock_fc = types.FunctionCall(
        name="probe_tool",
        args={"query": "test query"},
        id="call_probe_001",
    )
    mock_resp = MagicMock()
    mock_resp.text = None
    mock_resp.function_calls = [mock_fc]
    mock_resp.candidates = []
    mock_sdk.models.generate_content.return_value = mock_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_with_tools("Run probe", [tool])

    # Model returned the function call
    assert len(result.function_calls) == 1
    assert result.function_calls[0].name == "probe_tool"

    # CRITICAL VERIFICATION: Callable was NOT executed!
    assert executed is False


def test_tool_registry_passed_directly_to_generate_with_tools():
    """Test that a ToolRegistry instance can be passed directly as tools collection."""
    registry = ToolRegistry()
    registry.register(create_sample_search_tool())
    registry.register(create_sample_inspect_tool())

    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = MagicMock(text="Exploration complete", function_calls=None, candidates=[])
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    result = client.generate_with_tools("Investigate codebase", registry)

    assert isinstance(result, GeminiResponse)
    call_args = mock_sdk.models.generate_content.call_args
    declarations = call_args.kwargs["config"].tools[0].function_declarations
    assert len(declarations) == 2
    names = {d.name for d in declarations}
    assert names == {"search_code", "inspect_file"}


def test_automatic_function_calling_explicitly_disabled():
    """Test that automatic function calling is explicitly disabled in the SDK configuration."""
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = MagicMock(text="Result", function_calls=None, candidates=[])
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    client.generate_with_tools("Test prompt", [create_sample_search_tool()])

    call_args = mock_sdk.models.generate_content.call_args
    assert call_args is not None
    config = call_args.kwargs.get("config")
    assert config is not None
    assert config.automatic_function_calling is not None
    assert config.automatic_function_calling.disable is True


def test_raw_sdk_response_preserved_intact():
    """Test that the original SDK response object is preserved untouched in GeminiResponse.raw_response."""
    mock_sdk = MagicMock()
    mock_resp = MagicMock()
    mock_resp.text = "Answer"
    mock_resp.function_calls = None
    mock_resp.candidates = ["mock_candidate"]
    mock_resp.usage_metadata = {"total_tokens": 42}
    mock_sdk.models.generate_content.return_value = mock_resp

    client = GeminiClient(api_key="mock-key", client=mock_sdk)
    result = client.generate_with_tools("Test prompt", [create_sample_search_tool()])

    assert result.raw_response is mock_resp
    assert result.raw_response.candidates == ["mock_candidate"]
    assert result.raw_response.usage_metadata == {"total_tokens": 42}


def test_tools_sequence_validation_and_exclusion_of_strings_and_bytes():
    """Test tools parameter sequence validation, accepting tuples and rejecting strings/bytes/non-Tools."""
    mock_sdk = MagicMock()
    mock_sdk.models.generate_content.return_value = MagicMock(text="Result", function_calls=None, candidates=[])
    client = GeminiClient(api_key="mock-key", client=mock_sdk)

    # Valid tuple of Tool instances
    tool = create_sample_search_tool()
    res = client.generate_with_tools("Test prompt", (tool,))
    assert isinstance(res, GeminiResponse)

    # Rejection of string as tools
    with pytest.raises(TypeError, match="must be a Sequence\\[Tool\\]"):
        client.generate_with_tools("Test prompt", "not_a_tool_sequence")

    # Rejection of bytes as tools
    with pytest.raises(TypeError, match="must be a Sequence\\[Tool\\]"):
        client.generate_with_tools("Test prompt", b"not_a_tool_sequence")

    # Rejection of sequence containing non-Tool elements
    with pytest.raises(TypeError, match="All elements in tools sequence must be Tool instances"):
        client.generate_with_tools("Test prompt", [tool, "not_a_tool"])  # type: ignore[list-item]

    # Rejection of other invalid types (e.g., int, dict)
    with pytest.raises(TypeError, match="must be a Sequence\\[Tool\\]"):
        client.generate_with_tools("Test prompt", 12345)  # type: ignore[arg-type]
