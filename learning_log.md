# RepoSherpa — Learning Log

## Project Objective

Developers frequently encounter large, unfamiliar codebases where documentation is missing, outdated, or incomplete. Answering fundamental questions such as *"How does `malloc()` work in this implementation?"*, *"Trace the execution flow of `realloc()`"*, or *"Which functions modify block metadata?"* requires hours of manual code navigation, reading header files, tracking pointer indirection, and deciphering call hierarchies.

**RepoSherpa** is an autonomous software exploration and codebase understanding agent. Instead of requiring developers to manually grep and trace complex code paths, RepoSherpa autonomously investigates source files, extracts abstract syntax trees, inspects symbol definitions and cross-references, and synthesizes accurate, evidence-backed explanations with concrete file and line number citations.

---

## Technology Stack

### Currently Installed Dependencies (Active in `backend/.venv`)

| Package / Tool | Version | Purpose in RepoSherpa | Status |
| :--- | :--- | :--- | :--- |
| **Python** | 3.12.10 | Core agent runtime and execution environment | **Installed** (`backend/.venv`) |
| **pip** | 26.3 | Package management for virtual environment | **Installed** |
| **python-dotenv** | 1.2.4 | Loads local configuration & API credentials from `.env` files | **Installed** |
| **pydantic** | 2.14.2 | Data validation, agent state schema modeling, and tool call serialization | **Installed** |
| **pytest** | 9.2.0 | Test runner and assertion framework for agent unit and integration tests | **Installed** |
| **google-genai** | 2.34.0 | Official Google Gen AI SDK for Gemini models (pinned `<3.0.0`) | **Installed** |

### Planned Technologies (Not Yet Installed / Implemented)

| Technology | Purpose in RepoSherpa | Status |
| :--- | :--- | :--- |
| **FastAPI** | High-performance asynchronous REST and streaming API layer | *Planned (Milestone 5)* |
| **Uvicorn** | ASGI web server implementation for FastAPI | *Planned (Milestone 5)* |
| **Tree-sitter** | Concrete syntax tree (CST) and abstract syntax tree (AST) multi-language parsing | *Planned (Milestone 2)* |
| **SQLite (sqlite3)** | Persistent session storage, query history, and execution trace logging | *Planned (Milestone 4)* |
| **React + Tailwind CSS** | Interactive web client for dialogue, trace visualization, and code citations | *Planned (Milestone 6)* |

---

## Development Progress

- [x] **Milestone 0: Initial Project Setup & Architecture Baseline** *(Completed: 2026-11-04)*
  - Initialized modular backend package structure (`backend/app/{api,agent,llm,tools,repository,storage,core}`).
  - Established project documentation (`README.md`, `docs/architecture.md`, `learning_log.md`).
  - Configured environment template (`backend/.env.example`) and `.gitignore` baseline.
  - Created `LICENSE` (MIT).
- [x] **Phase 1, Step 1: Environment Setup & Agent Foundation** *(Completed: 2026-11-04)*
  - Created dedicated Python 3.12 virtual environment at `backend/.venv`.
  - Upgraded pip to v26.3 and installed minimal dependency set (`python-dotenv`, `pydantic`, `pytest`).
  - Updated `backend/requirements.txt` to reflect the active dependency baseline.
  - Updated `.gitignore` to explicitly ignore `backend/.venv/` while keeping `.env.example` tracked.
  - Scaffolded initial agent engine files with module docstrings: `controller.py`, `state.py`, `executor.py`, `context.py`.
- [x] **Phase 1, Step 2A: Implement Agent State Model** *(Completed: 2026-11-04)*
  - Implemented `AgentStatus` enum (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`).
  - Implemented `AgentState` Pydantic model (`session_id`, `repository_id`, `user_query`, `observations`, `tool_history`, `iteration`, `status`, `final_answer`).
  - Enforced mutable list isolation with `Field(default_factory=list)`.
  - Added unit test suite `backend/tests/test_agent_state.py` (7 tests, 100% pass rate).
- [x] **Phase 1, Step 2B: Design and Implement Tool Registry** *(Completed: 2026-11-04)*
  - Implemented `Tool` Pydantic model (`name`, `description`, `parameter_schema`, `func`) with validation.
  - Implemented `ToolRegistry` maintaining catalogue of tools with unique naming, lookup, and listing.
  - Enforced decoupling between tool registration and tool execution.
  - Added unit test suite `backend/tests/test_tool_registry.py` (7 tests, 100% pass rate).
- [x] **Phase 1, Step 2C: Implement Tool Executor** *(Completed: 2026-11-04)*
  - Implemented `ToolExecutionResult` Pydantic model (`tool_name`, `success`, `output`, `error`).
  - Implemented `ToolExecutor` class interacting with `ToolRegistry`.
  - Validated arguments type (`dict`) and inspected callable signatures using `inspect.signature`.
  - Enforced rejection of unknown tools, missing required arguments, and unexpected arguments without invocation.
  - Isolated runtime execution errors within try/except boundary, returning structured failure results rather than crashing.
  - Created unit test suite `backend/tests/test_tool_executor.py` (9 tests, 100% pass rate).
- [x] **Phase 1, Step 3A: Gemini LLM Client Integration** *(Completed: 2026-11-04)*
  - Installed official `google-genai` SDK (<3.0.0, v2.34.0) inside `backend/.venv`.
  - Configured `backend/.env.example` with `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.8-flash`.
  - Implemented `GeminiClient` in `backend/app/llm/client.py` with normalized `GeminiResponse` output.
  - Provided separate live connection test in `backend/scripts/test_gemini_connection.py`.
  - Created unit test suite `backend/tests/test_gemini_client.py` using mocking (9 tests, 100% pass rate).
- [x] **Phase 1, Step 3B: Gemini Manual Function Calling Interface & Boundary Hardening** *(Completed: 2026-11-05)*
  - Implemented `convert_tool_to_gemini_declaration` converting RepoSherpa `Tool` objects into `types.FunctionDeclaration`.
  - Enforced critical boundary: tool callables (`tool.func`) are NEVER passed to Gemini; only `name`, `description`, and `parameter_schema` are sent.
  - Implemented `FunctionCallRequest` Pydantic model capturing function name, arguments dict, and call ID.
  - Extended `GeminiClient` with `generate_with_tools(prompt, tools)`.
  - Explicitly disabled automatic function execution via `types.GenerateContentConfig(automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))`.
  - Strictly normalized responses into `GeminiResponse` with `function_calls` list while preserving untouched `raw_response` for future multi-turn turns.
  - Hardened input validation: harmonized `Sequence[Tool]` annotations with runtime checks excluding `str` and `bytes` and enforcing `Tool` type across all sequence items.
  - Configured workspace-level and backend-level `pytest.ini` with `testpaths` and `pythonpath` for frictionless test execution.
  - Created comprehensive unit test suite `backend/tests/test_gemini_function_calling.py` (15 tests, 100% pass rate; 47 total project tests).
- [x] **Phase 1, Stage B: Connect Gemini Function Calling to ToolExecutor** *(Completed: 2026-11-05)*
  - Implemented `ToolCallHandler` in `backend/app/agent/tool_handler.py` with dependency-injected `ToolExecutor`.
  - Mediated all Gemini function calls sequentially through `ToolExecutor.execute()`, guaranteeing no arbitrary execution or `eval`/`exec`.
  - Converted execution outputs into JSON-compatible `FunctionResponseData` with recursive serialization, circular reference protection, and secret scrubbing.
  - Implemented `GeminiClient.send_function_responses()` preserving original conversation structure (user prompt, untouched model call turn from `raw_response`, user tool response turn).
  - Maintained disabled automatic function calling and retained tool declarations for subsequent turns.
  - Created unit test suite `backend/tests/test_tool_handler.py` (16 tests, 100% pass rate; 63 total project tests).
  - Created standalone offline demonstration script `backend/scripts/demo_round_trip.py`.
- [x] **Phase 1, Step 4: Autonomous Agent Controller Loop** *(Completed: 2026-12-02)*
  - Implemented `AgentController` in `backend/app/agent/controller.py` coordinating `AgentState`, `GeminiClient`, `ToolRegistry`, and `ToolCallHandler` via dependency injection.
  - Built synchronous investigation loop with configurable `max_iterations` (default 10), recording observations, structured `tool_history`, and iteration count across multi-turn rounds.
  - Enforced termination criteria: text response completion (`COMPLETED`), maximum iterations (`FAILED`), empty model responses (`FAILED`), and unrecoverable exceptions with secret scrubbing (`FAILED`).
  - Allowed failed tool executions to return structured error responses to Gemini so the model can recover rather than halting the investigation.
  - Extended `GeminiResponse` and `GeminiClient.send_function_responses()` with `conversation_history` accumulation so multi-round tool calls preserve every prior user prompt, model candidate turn, and tool response turn.
  - Created mocked unit and integration test suite `backend/tests/test_agent_controller.py` (15 tests, 100% pass rate; 78 total project tests).
- [ ] **Phase 1, Step 5: Agent Context Management & Token Windowing** *(Planned)*
  - Model context assembly, system prompts, and token budget strategies.
- [ ] **Milestone 2: Repository Intelligence Layer & Tree-sitter Parser** *(Planned)*
  - Multi-language AST parsing and node extraction.
  - Symbol search, function outline generation, and line-level reference extraction.
- [ ] **Milestone 3: Structured Query & Citation Protocol** *(Planned)*
  - Grounded code citation synthesis with exact file and line coordinates.
- [ ] **Milestone 4: Persistent SQLite Storage Layer** *(Planned)*
  - Session models, execution traces, and query history storage.
- [ ] **Milestone 5: FastAPI Routes & Streaming Endpoints** *(Planned)*
  - Session lifecycle endpoints and Server-Sent Events / streaming trace logs.
- [ ] **Milestone 6: React Frontend Interface** *(Planned)*
  - Chat interface, live trace inspector, and syntax-highlighted code citation viewer.

---

## Technical Concepts Learned

### 1. Abstract Syntax Tree (AST) Parsing via Tree-sitter
- **What it means**: An Abstract Syntax Tree (and Tree-sitter's Concrete Syntax Tree) represents the hierarchical grammatical structure of source code as parsed according to formal language grammars.
- **Why it is needed in RepoSherpa**: LLMs often hallucinate function signatures, assume nonexistent parameters, or miss indirect references when relying purely on regex searches. Tree-sitter gives RepoSherpa deterministic, syntax-aware querying (e.g., finding exact function bodies, parameter lists, caller-callee relationships, and struct field definitions) regardless of code formatting.
- **How it works internally**: Tree-sitter generates incremental, GLR-based parsers from context-free grammars. It produces a syntax tree containing named nodes (e.g., `function_definition`, `compound_statement`, `identifier`) with exact start/end byte offsets and row/column coordinates in the original file.
- **How we plan to implement it**: The Repository Intelligence Layer will wrap Tree-sitter language grammars, providing high-level tools such as `get_symbol_outline`, `find_function_definition`, and `extract_struct_definition` that return clean node slices and line coordinates to the agent.
- **Important technical observations**: Tree-sitter operates locally and fast (written in C with Python bindings), avoiding the latency and cost of vector embeddings while guaranteeing 100% syntactical fidelity.

### 2. Custom Autonomous Agent Execution Loop
- **What it means**: An explicit iterative control loop (`while not terminated: decide -> act -> observe`) written in native Python code without relying on external orchestration engines like LangGraph or AutoGen.
- **Why it is needed in RepoSherpa**: Frameworks like LangGraph introduce abstraction layers, opinionated state graphs, and debugging complexity that obscure error handling, tool failures, and context compaction. Building our own loop gives us full control over token budgets, step-by-step trace logging, loop termination guards, and streaming intermediate thoughts.
- **How it works internally**: 
  1. The loop maintains an execution state (conversation history, tool observations, accumulated evidence).
  2. It formats the context and presents tool definitions to the LLM.
  3. When the LLM outputs a tool call, the loop validates arguments, invokes the corresponding repository inspection tool, and appends the result to context as an observation.
  4. If the LLM produces a final answer or termination criteria are met (max steps, no progress, or sufficient evidence), the loop halts and returns the synthesized explanation.
- **How we plan to implement it**: Implemented in `backend/app/agent/` as an asynchronous orchestrator with pluggable tools and persistent step logging.
- **Important technical observations**: Guardrails against infinite loops (max iteration caps, repeated tool call detection) are mandatory for autonomous investigation workflows.

### 3. Evidence-Backed Grounding
- **What it means**: The requirement that every claim, explanation, or execution trace made by the agent must be directly anchored to an exact file path and line number verified by the Repository Intelligence Layer.
- **Why it is needed in RepoSherpa**: Developers will not trust an AI agent that describes a codebase with vague or inaccurate statements. Grounding ensures the user can immediately jump to the exact lines in their IDE and verify the agent's explanation.
- **How it works internally**: The agent cannot invent citations; citations must originate from tool call outputs produced by Tree-sitter or the file inspector.
- **How we plan to implement it**: The explanation synthesizer will correlate findings against the list of retrieved AST node coordinates, formatting markdown citations with explicit `filepath#Lstart-Lend` references.
- **Important technical observations**: Enforcing citations in the system prompt alone is insufficient; the tool interface must structure results so that file locations and code snippets are strictly paired.

### 4. Virtual Environments & Dependency Isolation
- **What it means**: A self-contained directory tree that contains a specific Python interpreter executable alongside its own isolated set of packages and command-line scripts, decoupled from system-wide or user-wide installations.
- **Why it is needed in RepoSherpa**: Code analysis tools, language grammars, and validation libraries depend on specific versions of underlying packages. Sharing a global Python environment risks version collisions (e.g., conflicting Pydantic v1 vs v2 dependencies across projects), breaks reproducibility, and clutters the host OS.
- **How it works internally**: Python's `venv` module creates a lightweight directory structure with a `pyvenv.cfg` configuration file that points to the base executable, symlinks or copies the interpreter binary into `Scripts/` (or `bin/` on POSIX), and alters `sys.prefix` and `site-packages` search paths so that `pip install` writes solely inside the environment's `Lib/site-packages`.
- **How we implemented it**: Initialized `.venv` directly inside `backend/` using Python 3.12.10 (`backend/.venv`), verified that `sys.executable` resolves to the local venv path, upgraded local pip to v26.3, and added `backend/.venv/` to `.gitignore`.
- **Important technical observations**: Windows Store Python execution aliases (`AppData\Local\Microsoft\WindowsApps\python.exe`) act as reparse points with security constraints; executing virtual environment binaries directly via `backend\.venv\Scripts\python.exe` bypasses these alias restrictions cleanly.

### 5. Structured State Modeling and Runtime Validation with Pydantic
- **What it means**: A data modeling and validation library that parses standard Python type annotations at runtime to enforce strict schema boundaries, type coercion, and immutability.
- **Why it is needed in RepoSherpa**: Autonomous agents are vulnerable to unpredictable LLM outputs (e.g., malformed JSON, missing tool parameters, unexpected type casting). Pydantic allows RepoSherpa to define strongly typed schemas for agent execution states, investigation history, and tool invocation payloads.
- **How it works internally**: Pydantic's core is implemented in Rust (`pydantic-core`), providing microsecond-level serialization and validation performance. It parses incoming dictionaries against declared `BaseModel` attributes, automatically validating constraints and generating schema definitions (JSON Schema) that can be passed directly to LLM tool definitions.
- **How we plan to implement it**: `backend/app/agent/state.py`, `backend/app/tools/registry.py`, `backend/app/tools/executor.py`, and `backend/app/llm/client.py` use Pydantic models to represent step records, tool specifications, execution results, LLM responses, and agent memory state.
- **Important technical observations**: Using Pydantic enables bidirectional safety: validating LLM tool calls coming into the agent, and generating accurate OpenAI/Gemini-compatible function calling schemas going out to the model.

### 6. Automated Testing Framework with Pytest
- **What it means**: An idiomatic, extensible Python testing framework supporting simple assertions, test discovery, fixtures, and parameterized testing without the boilerplate of standard `unittest`.
- **Why it is needed in RepoSherpa**: Building an autonomous agent loop and code parsing pipeline requires rigorous regression testing. Every state transition, tool execution guard, context truncation logic, and AST query must be testable deterministically without calling expensive live LLM endpoints.
- **How it works internally**: Pytest traverses project folders matching `test_*.py` or `*_test.py` files, rewrites assert statements using AST introspection to provide detailed inspection of failed assertions, and uses dependency injection for fixtures.
- **How we plan to implement it**: `backend/tests/` houses unit tests for the agent state machine, tool executors, and repository parsing modules, executed via the virtual environment's `pytest` runner.
- **Important technical observations**: Keeping Pytest installed early ensures that test-driven development can be practiced as each component is implemented.

### 7. Minimalist Dependency Scaffolding (Just-In-Time Dependencies)
- **What it means**: The discipline of only installing packages when an immediate, verified architectural need exists, rather than importing broad, speculative frameworks upfront.
- **Why it is needed in RepoSherpa**: Prematurely adding libraries like LangChain, LangGraph, ChromaDB, or heavy vector engines introduces massive dependency graphs (often 100+ transitive packages), slows environment builds, obfuscates execution tracing, and commits the project to framework opinions before the fundamental agent mechanics are mastered.
- **How we implemented it**: Restricted Phase 1 dependencies to only essential packages: `python-dotenv`, `pydantic`, `pytest`, and `google-genai`.
- **Important technical observations**: Fewer dependencies mean faster CI/CD runs, zero unneeded binary compilations, easier debugging, and full understanding of every line of code running in the agent loop.

### 8. Agent State in Autonomous Systems
- **What it means**: The structured data snapshot tracking the ongoing investigation lifecycle, user intent, accumulated tool findings, execution logs, and current operational status.
- **Why it is needed in RepoSherpa**: Without explicit state, an autonomous agent has no memory of what it has already explored, which tools succeeded or failed, or whether it has fulfilled the user's inquiry. It provides the single source of truth for the decision loop.
- **How it works internally**: An in-memory Pydantic model (`AgentState`) holds session identity, the original query, dynamic observation records, tool call histories, step iteration counters, and lifecycle status (`AgentStatus`).
- **How we implemented it**: Implemented in `backend/app/agent/state.py` using Pydantic `BaseModel` with strict typing and default factories.
- **Important technical observations**: Agent state must remain decoupled from specific LLM vendors and tool implementations, enabling straightforward serialization, checkpointing, and testing.

### 9. Factory Defaults for Mutable State Attributes (`default_factory`)
- **What it means**: Instantiating container types (lists, dicts, sets) via callable factories rather than passing mutable literals as default values.
- **Why it is needed in RepoSherpa**: In Python, assigning `observations: list = []` as a field default can lead to subtle cross-instance bugs where different investigation sessions inadvertently mutate and share the exact same list instance in memory.
- **How it works internally**: Pydantic's `Field(default_factory=list)` calls `list()` freshly every time a new `AgentState` object is instantiated, guaranteeing instance isolation.
- **How we implemented it**: Applied `Field(default_factory=list)` to `observations` and `tool_history`.
- **Important technical observations**: Verified through unit tests that appending items to one session's observations does not alter another session's observations list.

### 10. Tool Registry and Catalogue Pattern in Autonomous Agents
- **What it means**: A centralized, structured registry that maintains the inventory of capabilities (tools) available to the agent, capturing metadata (unique name, natural language description, argument schema) and mapping them to their corresponding Python callables.
- **Why it is needed in RepoSherpa**: An autonomous agent cannot reason about codebase actions without knowing what capabilities exist. The registry provides a single source of truth for all tools that can be exposed to the LLM and subsequently dispatched.
- **How it works internally**: Stores `Tool` instances keyed by unique tool names in an internal dictionary. Provides lookup, uniqueness checks, and listing methods without executing any tools.
- **How we implemented it**: Implemented in `backend/app/tools/registry.py` with `Tool` and `ToolRegistry`.
- **Important technical observations**: Decoupling tool registration from tool execution ensures that catalog management is passive, safe, and free from unintended side effects during system initialization or model prompting.

### 11. Decoupling Tool Registration from Tool Execution
- **What it means**: The strict architectural boundary separating the declaration and cataloging of a tool from its runtime invocation, argument parsing, error trapping, and side-effect handling.
- **Why it is needed in RepoSherpa**: When building prompts or selecting tools, the agent engine frequently reads tool metadata (names, schemas, descriptions). If registration or listing triggered code execution, the system could introduce unintended side effects, security holes, or network calls before the agent even decides to act.
- **How it works internally**: The `ToolRegistry` treats `func` as an uncalled callable reference. Invocation is strictly relegated to the Tool Executor (`backend/app/tools/executor.py`).
- **How we implemented it**: Designed `ToolRegistry` methods (`register`, `get`, `list_tools`) to operate solely as dictionary lookups, confirmed via unit tests ensuring zero invocations.
- **Important technical observations**: Allows the LLM prompt generator to inspect tool schemas across hundreds of tools without invoking or binding them prematurely.

### 12. Exposing Tool Schemas and Descriptions to LLMs
- **What it means**: Translating Python function signatures and Pydantic parameter definitions into provider-compatible JSON Schema specifications that an LLM can parse and generate structured arguments for.
- **Why it is needed in RepoSherpa**: Modern LLM APIs (OpenAI function calling, Anthropic tool use, Gemini tools) require tools to be declared in a specific format (`name`, `description`, `parameters: {type: 'object', properties: ...}`). The Tool Registry stores this metadata so the external LLM layer can serialize it without touching implementation code.
- **How it works internally**: Each `Tool` carries a `description` explaining its semantic purpose and a `parameter_schema` defining the JSON Schema for required and optional arguments.
- **How we plan to implement it**: The LLM integration layer iterates over tools and formats each tool's name, description, and parameter_schema into Gemini's `types.FunctionDeclaration` objects.
- **Important technical observations**: Precise tool descriptions are critical for autonomous agents; vague descriptions cause the LLM to choose the wrong tool or guess invalid argument shapes.

### 13. Tool Execution Engine and Runtime Error Boundaries
- **What it means**: The dedicated runtime execution component responsible for resolving, validating, and invoking tools while guaranteeing that execution failures, missing parameters, or exceptions do not crash the agent process.
- **Why it is needed in RepoSherpa**: When an autonomous agent explores an unfamiliar repository, tool invocations will occasionally fail (e.g., syntax errors in files, unparseable ASTs, invalid paths, or missing arguments from the LLM). The executor wraps every invocation in a controlled boundary, returning a structured `ToolExecutionResult` containing error context so the agent can reason about the failure, adjust its plan, and recover.
- **How it works internally**: Receives tool name and argument dictionary; checks `isinstance(arguments, dict)`; retrieves the tool from `ToolRegistry`; validates parameters with `inspect.signature`; invokes `tool.func(**arguments)` within try/except; wraps the return value or exception into `ToolExecutionResult`.
- **How we implemented it**: Implemented in `backend/app/tools/executor.py` via `ToolExecutor` and `ToolExecutionResult`.
- **Important technical observations**: Decoupling execution from the registry ensures the catalogue remains purely declarative and immutable at runtime.

### 14. Dynamic Signature Validation with `inspect.signature`
- **What it means**: Using Python's standard library `inspect` module to inspect callable parameter names, default values, and parameter kinds at runtime before invoking the function.
- **Why it is needed in RepoSherpa**: LLMs produce dynamic tool arguments that may omit mandatory fields or include hallucinated attributes. Checking the signature allows immediate rejection of malformed requests before any underlying code executes.
- **How it works internally**: Extracts `sig.parameters`, identifies required parameters (those without default values), allowed parameters, and verifies whether variable keywords (`**kwargs`) are accepted. Uses `sig.bind(**arguments)` to test parameter binding.
- **How we implemented it**: `ToolExecutor.execute()` parses `sig.parameters`, checks missing required parameters and unexpected parameters, and binds arguments before calling `tool.func`.
- **Important technical observations**: Signature validation acts as an immediate runtime barrier. Full JSON Schema validation against `parameter_schema` is planned for a subsequent milestone.

### 15. Prevention of Arbitrary Code Execution (`eval`/`exec` avoidance)
- **What it means**: Strictly refusing to evaluate dynamic strings or arbitrary Python code received from external models or user inputs.
- **Why it is needed in RepoSherpa**: An autonomous agent with arbitrary code execution capabilities poses severe security and stability risks (accidental deletions, shell injection, infinite loops).
- **How it works internally**: The executor exclusively invokes pre-registered Python callables retrieved from `ToolRegistry` by exact string matching. No `eval()`, `exec()`, or dynamic imports are permitted.
- **How we implemented it**: Unknown tool names are rejected immediately, and execution is strictly limited to `tool.func(**arguments)`.
- **Important technical observations**: Hardening the execution boundary early prevents vulnerabilities as more complex AST and filesystem tools are added.

### 16. LLM Client Abstraction and Provider Encapsulation
- **What it means**: Isolating all provider-specific SDK calls, HTTP configurations, and authentication details into a dedicated module rather than leaking vendor classes across the agent engine.
- **Why it is needed in RepoSherpa**: If Google Gen AI imports or response formats permeate `AgentState` or `ToolExecutor`, switching providers or upgrading SDK versions would require rewriting the entire codebase.
- **How it works internally**: `GeminiClient` wraps `genai.Client`, translates inputs into SDK calls, handles API exceptions, and normalizes the response into a predictable Pydantic `GeminiResponse`.
- **How we implemented it**: Implemented in `backend/app/llm/client.py`, keeping all `google.genai` dependencies self-contained.
- **Important technical observations**: Decoupling enables easy testing through mocking without making expensive or brittle live API calls during CI/CD.

### 17. Official Google Gen AI SDK (`google-genai`) vs. Legacy Libraries
- **What it means**: The unified Python client library (`google-genai`) released by Google to supersede the legacy `google-generativeai` package, offering a standardized `Client` pattern across Gemini developer APIs and Vertex AI.
- **Why it is needed in RepoSherpa**: Provides direct, low-latency access to the Gemini 3.8 and 2.5 families with structured generation, function calling protocols, and modern Python typing.
- **How it works internally**: Organizes operations under sub-namespaces (such as `client.models.generate_content`) backed by HTTPX and HTTP/2 transport.
- **How we implemented it**: Installed `google-genai<3.0.0` (version 2.34.0) in `backend/.venv` and pinned it in `backend/requirements.txt`.
- **Important technical observations**: Version pinned below 3.0.0 to maintain long-term stability and compatibility.

### 18. Credential Hygiene via Environment Variables & `.env`
- **What it means**: Injecting sensitive secrets (API keys) at runtime from OS environment variables or local `.env` files rather than hardcoding them into source code or test fixtures.
- **Why it is needed in RepoSherpa**: RepoSherpa is open source / public repository material. Committing an API key to git causes credential leakage and immediate revocation.
- **How it works internally**: `.env` is listed in `.gitignore` (with `!.env.example` explicitly kept), and `python-dotenv` loads key-value pairs into `os.environ` on demand.
- **How we implemented it**: Configured `GEMINI_API_KEY=` in `backend/.env.example` and verified `.gitignore` rules prevent `.env` commits.
- **Important technical observations**: The client raises a clean `GeminiConfigError` if the key is missing, directing developers to setup instructions without ever echoing secrets.

### 19. Separation of Mocked Unit Tests and Live Connection Verification
- **What it means**: Writing deterministic unit tests that mock external network calls, complemented by a distinct, opt-in script for verifying live connectivity.
- **Why it is needed in RepoSherpa**: Unit tests must run fast (sub-second), offline, deterministically, and without consuming API quotas or failing on rate limits. Live connection tests, conversely, ensure that network paths, authentication tokens, and provider endpoints actually function end-to-end.
- **How it works internally**: Pytest runs tests using `unittest.mock.MagicMock` and `patch`. Live testing is decoupled into `backend/scripts/test_gemini_connection.py`.
- **How we implemented it**: Created mocked test suites in `backend/tests/` and a standalone CLI script in `backend/scripts/test_gemini_connection.py`.
- **Important technical observations**: The connection script safely checks if the API key exists before attempting calls, ensuring zero unintended failures when run unconfigured.

### 20. Manual Function Calling Protocol in Autonomous Agents
- **What it means**: Having the LLM output structured JSON requests for tool calls, while the Python host application retains complete control over validating, approving, and executing those calls via its own `ToolExecutor`.
- **Why it is needed in RepoSherpa**: Automatic function calling mechanisms in high-level SDKs execute functions inside the client wrapper without host oversight. RepoSherpa requires full control over step iteration budgeting, state mutation in `AgentState`, security checks, and AST logging.
- **How it works internally**: The client passes tool declarations to Gemini; when the model returns a tool invocation request, RepoSherpa captures it in `GeminiResponse.function_calls` without invoking any code.
- **How we implemented it**: Implemented in `backend/app/llm/client.py` through `generate_with_tools()`, keeping the model as a pure decision engine and our Python engine as the deterministic executor.
- **Important technical observations**: Never pass arbitrary Python callables to third-party SDKs for automatic execution.

### 21. Function Calling vs. Automatic Function Execution
- **What it means**: The fundamental architectural distinction between an LLM declaring intent to call a tool (function calling) versus a library or SDK automatically executing that tool on the host system (automatic execution).
- **Why it is needed in RepoSherpa**: In codebase exploration, tool executions have consequences: reading files, allocating memory, querying ASTs. An agent must step through an explicit loop (`decide -> validate -> execute -> observe -> record`), allowing inspection, token budgeting, and step limits. Automatic SDK execution bypasses this loop and destroys auditability.
- **How it works internally**: The client transmits only `types.FunctionDeclaration` (name, description, parameter schema) to Gemini. When Gemini returns `FunctionCall` objects, `GeminiClient` normalizes them into `FunctionCallRequest` records without invoking the callable.
- **How we implemented it**: `GeminiClient.generate_with_tools()` only returns structured tool requests; invocation remains solely with `ToolExecutor`.
- **Important technical observations**: Unit tests rigorously assert that tool callables are never called during model generation.

### 22. Declarative Tool Schema Binding via `google.genai.types.FunctionDeclaration`
- **What it means**: Transforming internal tool definitions into Google Gen AI's OpenAPI/JSON Schema compatible `FunctionDeclaration` objects wrapped inside `types.Tool(function_declarations=[...])`.
- **Why it is needed in RepoSherpa**: The Gemini model requires explicit schema definitions (`parameters_json_schema`) to generate syntactically correct argument dictionaries matching tool parameters.
- **How it works internally**: `convert_tool_to_gemini_declaration` maps `tool.name`, `tool.description`, and `tool.parameter_schema` to `types.FunctionDeclaration`. Missing, empty, or non-object schemas are explicitly rejected.
- **How we implemented it**: Implemented in `backend/app/llm/client.py` with strict schema validation.
- **Important technical observations**: Decoupling internal `Tool` models from SDK types keeps the codebase modular and testable without live network dependencies.

### 23. Structured Function-Call Response Normalization
- **What it means**: Normalizing diverse response shapes (text-only, single function call, multiple parallel function calls, or mixed text and calls) into a predictable container (`GeminiResponse`).
- **Why it is needed in RepoSherpa**: Downstream components (agent controller, prompt builder, executor) need a consistent interface that cleanly indicates whether the model chose to answer in prose or request tool actions.
- **How it works internally**: Extracts text from candidate content parts, iterates over `response.function_calls`, extracts argument dictionaries, and preserves `raw_response` for multi-turn conversational history.
- **How we implemented it**: `GeminiResponse` contains `text`, `model`, `function_calls: list[FunctionCallRequest]`, and helper property `has_function_calls`.
- **Important technical observations**: Preserving the raw SDK response is critical for subsequent turns, where Gemini expects the exact candidate `content` structure paired with corresponding `FunctionResponse` blocks.

### 24. Explicit Disabling of SDK Automatic Function Calling (`AutomaticFunctionCallingConfig`)
- **What it means**: Explicitly configuring the underlying LLM client library to prevent it from automatically executing Python functions or callables in the background.
- **Why it is needed in RepoSherpa**: High-level SDKs (like `google-genai`) sometimes attempt automatic execution if functions or callables are supplied or inferred. In RepoSherpa, the agent engine alone must govern tool execution through `ToolExecutor`, state tracking in `AgentState`, and security boundaries. Relying on default SDK behavior is risky; setting `disable=True` provides an ironclad configuration guarantee.
- **How it works internally**: `types.GenerateContentConfig(tools=[gemini_tool], automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))` is passed directly to `models.generate_content`.
- **How we implemented it**: In `backend/app/llm/client.py`, `generate_with_tools` explicitly passes this configuration on every invocation.
- **Important technical observations**: Verified through unit tests asserting that `config.automatic_function_calling.disable is True` in the parameters received by the client model interface.

### 25. Untouched Vendor Response Preservation (`raw_response`)
- **What it means**: Retaining the exact, unmodified SDK response object within the application's normalized response model (`GeminiResponse.raw_response`).
- **Why it is needed in RepoSherpa**: When communicating with multi-turn LLMs (like Gemini), following up on a tool call requires submitting the model's exact candidate `content` structure back to the API alongside the `function_response` parts. If the host application reconstructs, strips, or alters the candidate structure, the API may reject the conversational context or lose critical call metadata.
- **How it works internally**: `GeminiResponse` assigns `raw_response=response` directly, preserving all candidates, parts, and token metadata without modification.
- **How we implemented it**: Tested with assertions confirming identity (`assert result.raw_response is mock_resp`).
- **Important technical observations**: `GeminiResponse` uses `model_config = ConfigDict(arbitrary_types_allowed=True)` to permit storage of third-party SDK response objects without validation overhead.

### 26. Sequence Type Annotation Consistency and String/Bytes Exclusion
- **What it means**: Aligning Python type annotations (`Sequence[Tool]`) with runtime validation checks, specifically guarding against Python's typing quirk where `str` and `bytes` satisfy `collections.abc.Sequence`.
- **Why it is needed in RepoSherpa**: If a function declares `tools: Sequence[Tool]`, passing a string (e.g. `"search_code"`) would pass a naive `isinstance(tools, Sequence)` check, leading to iteration over individual characters rather than `Tool` instances.
- **How it works internally**: The validation checks `isinstance(tools, Sequence) and not isinstance(tools, (str, bytes))` and then iterates over elements to verify `isinstance(item, Tool)`.
- **How we implemented it**: Implemented in `backend/app/llm/client.py` within `generate_with_tools`.
- **Important technical observations**: Harmonizing static typing and runtime validation prevents hard-to-diagnose type errors before API calls are initiated.

### 27. ToolCallHandler as Application-Mediated Function Execution Boundary
- **What it means**: An explicit intermediary component that consumes normalized LLM function-call requests, coordinates their execution strictly through `ToolExecutor`, and encapsulates the results into structured response envelopes.
- **Why it is needed in RepoSherpa**: Gemini outputting a function call is only a proposal. The application must mediate the call to enforce access policies, validate signatures, isolate errors, and capture observations in `AgentState`. The LLM client must never invoke Python callables directly.
- **How it works internally**: `ToolCallHandler` receives `FunctionCallRequest(name, arguments, call_id)`, calls `ToolExecutor.execute(name, arguments)`, and packages the resulting `ToolExecutionResult` into `FunctionResponseData`.
- **How we implemented it**: Implemented in `backend/app/agent/tool_handler.py`. Multiple calls in a single turn are executed sequentially.
- **Important technical observations**: `ToolCallHandler` does not import SDK network classes, maintaining complete decoupling from external LLM vendors.

### 28. Transforming Tool Execution Results into Structured Function Responses (`FunctionResponseData`)
- **What it means**: Converting internal execution outcomes into standard JSON-compatible objects formatted as `{"output": ...}` for success or `{"error": ...}` for failure, retaining matching function names and call IDs.
- **Why it is needed in RepoSherpa**: Tools may return arbitrary Python objects (Pydantic models, paths, bytes, sets, custom domain instances, or circular references). Gemini's API requires strict JSON objects. Sending non-serializable objects or raw Python stack traces causes API rejections or exposes internal system paths.
- **How it works internally**: `safe_json_serialize` traverses objects recursively, dumping Pydantic models to JSON dicts, converting paths and bytes to strings, resolving sets to lists, guarding against circular references with a visited set, and scrubbing sensitive credentials (`sanitize_string`).
- **How we implemented it**: Encapsulated in `safe_json_serialize()` and returned as `FunctionResponseData(name, response, call_id, execution_result)`.
- **Important technical observations**: Retaining the original `execution_result` on `FunctionResponseData` allows downstream agent components to inspect the raw result while sending the sanitized JSON dictionary to Gemini.

### 29. Gemini Multi-Turn Conversational Structure & Context Preservation
- **What it means**: Maintaining the rigorous multi-turn message exchange required by Gemini's function calling protocol across subsequent API calls.
- **Why it is needed in RepoSherpa**: In Gemini, answering a function call requires an exact conversational sequence:
  1. `role="user"`: Original prompt text.
  2. `role="model"`: The model's exact candidate content containing `function_call` parts.
  3. `role="user"`: The client's response turn containing `function_response` parts matching the call name and ID.
  Reconstructing the model's turn from plain text strips function call metadata and causes the API to reject the follow-up request.
- **How it works internally**: `GeminiClient.send_function_responses()` extracts the exact candidate `content` from `previous_response.raw_response`, appends the tool response turn with `types.Part(function_response=types.FunctionResponse(...))`, retains tool declarations, and sends the assembled `contents` list.
- **How we implemented it**: Implemented in `GeminiClient.send_function_responses()`.
- **Important technical observations**: Multi-turn generation still explicitly disables automatic function execution (`automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)`), ensuring full host control over any follow-up tool requests.

### 30. Communicating Tool Failures to LLMs Without Crashing
- **What it means**: Returning runtime execution failures, unknown tool errors, and argument mismatches as structured error payloads (`{"error": "..."}`) to the model rather than raising uncaught exceptions in the Python process.
- **Why it is needed in RepoSherpa**: In autonomous codebase exploration, tools frequently fail (missing files, syntax errors in targets, invalid arguments). Crashing terminates the investigation. Communicating the error in the function response allows the LLM to inspect the failure, correct its parameters, or choose an alternate tool.
- **How it works internally**: When `ToolExecutionResult.success` is False, `ToolCallHandler` constructs `response={"error": sanitize_string(str(result.error))}`. Gemini receives this in its function response turn and reasons about how to proceed.
- **How we implemented it**: Tested thoroughly in `test_tool_handler.py` across missing arguments, invalid arguments, unknown tools, and callable exceptions.
- **Important technical observations**: Internal tracebacks and file system absolute paths are sanitized to prevent leaking environment secrets to the LLM.

### 31. Mocked Round-Trip Verification vs. Live API Verification
- **What it means**: Distinguishing between deterministic unit tests that mock the external LLM client versus live connection verification against real provider endpoints.
- **Why it is needed in RepoSherpa**: Mocked tests run offline in milliseconds, consume no network quotas or API credits, and test edge cases deterministically. However, they only prove our internal contracts and data transformations. Live connection verification (e.g. `test_gemini_connection.py`) confirms external networking and credential validity.
- **How it works internally**: `test_round_trip_demonstration_mocked` and `backend/scripts/demo_round_trip.py` run full round-trips using `unittest.mock.MagicMock` with simulated `GenerateContentResponse` candidates.
- **How we implemented it**: Built both an automated test (`test_round_trip_demonstration_mocked`) and a runnable demonstration script (`demo_round_trip.py`).
- **Important technical observations**: Never conflate a successful mocked round trip with live API validation; both serve distinct, essential verification roles.

### 32. AgentController Coordination & Dependency Injection
- **What it means**: A dedicated orchestrator (`AgentController`) that owns the investigation lifecycle and multi-turn execution loop while delegating LLM communication (`GeminiClient`), tool metadata (`ToolRegistry`), and safe execution (`ToolCallHandler` / `ToolExecutor`) to injected dependencies.
- **Why it is needed in RepoSherpa**: If the controller directly implemented HTTP calls or executed Python callables inline, testing would require live APIs, switching models or adding repository tools would fracture business logic, and security boundaries could be bypassed. Coordinating through dependency injection keeps every component isolated, mockable, and focused on a single responsibility.
- **How it works internally**: `AgentController.__init__` accepts `gemini_client`, `tool_registry`, `tool_handler`, and `max_iterations` (default 10), verifying expected interfaces without instantiating hidden global singletons.
- **How we implemented it**: Implemented in `backend/app/agent/controller.py` and exported in `backend/app/agent/__init__.py`.
- **Important technical observations**: Duck-typed interface validation in `__init__` allows seamless injection of both production instances and `unittest.mock` test doubles.

### 33. Iterative Agent Execution Loop & Termination Criteria
- **What it means**: The explicit native Python loop (`generate_with_tools` -> inspect response -> execute tools via `ToolCallHandler` -> update `AgentState` -> `send_function_responses`) governed by deterministic halt conditions.
- **Why it works this way in RepoSherpa**:
  1. `create_initial_state()` creates an `AgentState` (`PENDING`), which `run()` immediately transitions to `RUNNING`.
  2. Each tool-calling round checks `state.iteration < self.max_iterations` before dispatching tools through `ToolCallHandler.handle_tool_calls()`.
  3. On each round, `state.iteration` increments by 1, successful tool outputs are appended to `state.observations`, and every tool call (success or failure) is recorded in `state.tool_history` (`iteration`, `tool_name`, `arguments`, `call_id`, `success`, `result`/`error`).
  4. Termination happens explicitly when: (a) Gemini returns a non-empty text response (`COMPLETED`), (b) `max_iterations` is exhausted (`FAILED` with clear explanation and no extra tool requests), (c) Gemini returns an empty response (`FAILED`), or (d) an unrecoverable exception occurs (`FAILED` with credential-scrubbed error message).
- **Important technical observations**: Tool-level execution failures (`ToolExecutionResult(success=False)`) are NOT treated as fatal; they are sent back to Gemini as `{"error": ...}` payloads so the model can recover with alternative queries.

### 34. Multi-Round Conversation History Accumulation in `GeminiClient`
- **What it means**: Retaining every prior turn (`user` prompt, `model` candidate `Content` with `function_call` parts, and `user` `function_response` parts) across arbitrary iterations of the agent loop.
- **Why it is needed in RepoSherpa**: During Stage B inspection for Step 4, we found that `GeminiClient.send_function_responses()` initially assembled only `[user_turn, model_content, tool_turn]` (a single follow-up hop). In an iterative agent loop where Gemini requests Tool A, inspects its result, and then requests Tool B, failing to accumulate prior turns drops Tool A and its result from context.
- **How it works internally**: `GeminiResponse` now includes `conversation_history: list[Any]`, populated initially by `generate_with_tools()` with `[user_turn]` and extended by each `send_function_responses()` call by appending `[model_content, tool_turn]` while keeping the exact candidate `Content` from `raw_response`.
- **How we implemented it**: Completed directly inside `GeminiClient` in `backend/app/llm/client.py` so `AgentController` never manipulates low-level `google.genai.types` objects.
- **Important technical observations**: Preserves 100% backwards compatibility with single-turn `send_function_responses` callers while enabling unbounded multi-round conversations.

---

## Architectural Decisions

### 1. Custom Agent Execution Loop vs. Frameworks (LangGraph / AutoGen)
- **Decision**: Build a custom agent execution loop in pure Python rather than using LangGraph, CrewAI, or other multi-agent orchestration frameworks.
- **Reasoning**:
  - *Maintainability & Debuggability*: Autonomous agents often fail in subtle ways (context saturation, repetitive tool queries, silent argument serialization errors). In a custom loop, execution state is transparent and every decision point can be logged and inspected.
  - *Lean Dependencies*: Eliminates large transitive dependency trees and rapidly changing API contracts typical of third-party agent frameworks.
  - *Deterministic Control*: Allows precise implementation of domain-specific halt conditions, context pruning strategies, and execution step persistence.

### 2. Tree-sitter AST Parsing vs. Vector Embeddings Alone
- **Decision**: Use Tree-sitter for deterministic code structure extraction rather than relying primarily on vector search / RAG.
- **Reasoning**:
  - *Precision over Similarity*: Answering *"Where is malloc defined and which functions does it call?"* requires structural syntax precision, not semantic text similarity. Vector embeddings frequently fail to distinguish between a function definition and its hundreds of call sites.
  - *Offline & Local*: Tree-sitter does not require embedding generation, vector stores, or external API calls to index source files.
  - *Multi-Language Grammars*: Tree-sitter supports C, C++, Python, JavaScript, TypeScript, Go, Rust, and others through unified tree traversal APIs.

### 3. SQLite Initially vs. External Databases or Vector Stores
- **Decision**: Use SQLite for session management and execution trace logging.
- **Reasoning**:
  - *Zero Setup*: SQLite is built into Python's standard library and operates as a single file, requiring no background daemon, Docker container, or cloud service.
  - *Sufficient Scale*: RepoSherpa is an investigative companion typically run per-developer or per-session; SQLite easily handles concurrent read/writes for local sessions with microsecond latency.
  - *Trace Auditing*: Relational tables provide straightforward querying for execution traces, tool logs, and session replays.

### 4. Separation of Agent Engine and Repository Intelligence Layer
- **Decision**: Strictly isolate the `agent/` (reasoning and decision-making) from `repository/` (code parsing and AST inspection).
- **Reasoning**:
  - *Decoupled Concerns*: The repository intelligence layer is completely deterministic; given a source file and query, it produces exact AST data. The agent engine is probabilistic and prompt-driven.
  - *Testability*: The repository parser can be thoroughly unit-tested on real codebases with zero LLM API calls or mock tokens.
  - *Pluggability*: If we later enhance the repository parser (e.g., adding incremental language server protocol LSP features or ctags), the agent engine remains untouched because it only communicates via standardized tool contracts.

### 5. Dedicated Project Virtual Environment (`backend/.venv`)
- **Decision**: Create an explicit virtual environment located directly in `backend/.venv` instead of relying on conda base or system Python.
- **Reasoning**:
  - *Encapsulation*: Isolates all backend Python dependencies within the repository directory.
  - *IDE Compatibility*: Modern editors (VS Code, Antigravity IDE, PyCharm) automatically detect `.venv` in the workspace or backend subfolder.
  - *Clean Deployment*: Makes packaging and CI reproduction trivial through `pip install -r requirements.txt`.

### 6. Minimal Baseline Dependencies (`python-dotenv`, `pydantic`, `pytest`, `google-genai`)
- **Decision**: Restrict initial installation strictly to `python-dotenv`, `pydantic`, `pytest`, and `google-genai`.
- **Reasoning**:
  - *Purpose-Driven Engineering*: Every dependency must justify its presence. We need environment configuration (`python-dotenv`), schema modeling for agent state (`pydantic`), a testing suite (`pytest`), and the official Gemini client (`google-genai`). All other libraries will be introduced in subsequent steps when their implementations begin.

### 7. Explicit Lifecycle Status via `AgentStatus` String Enum
- **Decision**: Define agent operational status as a subclass of `(str, Enum)` with values `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`.
- **Reasoning**:
  - *Validation*: Rejects arbitrary string statuses at runtime.
  - *Serialization*: Subclassing `str` ensures seamless JSON serialization and clean interoperability with FastAPI endpoints and SQLite without custom encoders.

### 8. Dedicated Passive Tool Registry without Execution Logic
- **Decision**: Keep `ToolRegistry` purely as an in-memory catalogue of `Tool` objects, strictly delegating execution to the `ToolExecutor`.
- **Reasoning**:
  - *Single Responsibility Principle*: The registry only tracks availability, uniqueness, and schemas. Error boundaries, timeouts, and observation capture belong in the execution layer.
  - *Safe Inspection*: Enables prompt builders and API layers to introspect tools and schemas without running arbitrary code.

### 9. Two-Phase Signature & Type Validation with Structured Failure Feedback
- **Decision**: Implement argument validation via dictionary type verification and `inspect.signature` introspection, returning structured `ToolExecutionResult(success=False, error=...)` instead of raising unhandled exceptions.
- **Reasoning**:
  - *Agent Loop Resilience*: Protects the agent loop from crashing on malformed LLM outputs while giving the model explicit error text to correct its arguments in the subsequent step.
  - *Current Scope*: Python callable signature validation is fully implemented. Full JSON Schema validation against `parameter_schema` is explicitly deferred to when LLM integration is introduced.

### 10. Manual Function Calling Architecture
- **Decision**: Explicitly bypass the SDK's automatic function execution in favor of manual tool request extraction and dispatching through `ToolExecutor`.
- **Reasoning**:
  - *Control & Safety*: RepoSherpa must mediate every tool execution, log steps into `AgentState.observations`, check iteration budgets, and prevent unauthorized system access.
  - *Decoupling*: Keeps LLM prompting completely decoupled from Python callable bindings.

### 11. Decoupled Live Connection Script
- **Decision**: Keep live API calls completely out of `pytest` test suites, providing `backend/scripts/test_gemini_connection.py` for user-directed verification.
- **Reasoning**:
  - Prevents CI/CD pipelines and local test runs from requiring active network connections or valid paid API keys.
  - Avoids quota consumption or accidental credential exposure during testing.

### 12. Strict Manual Execution Boundary in Gemini Client
- **Decision**: `GeminiClient` solely transmits declarations and parses requests; it never imports or invokes `ToolExecutor` or `tool.func`.
- **Reasoning**:
  - Preserves the Single Responsibility Principle. LLM communication and local tool execution are independent layers. The upcoming Agent Controller will bridge them.

### 13. Explicit Disabling of Automatic Function Calling via SDK Configuration
- **Decision**: Configure `automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)` in `types.GenerateContentConfig` for all tool-equipped generations.
- **Reasoning**:
  - Provides a definitive, configuration-level guarantee that the Google Gen AI client will never invoke local Python code or perform hidden automated multi-turn execution.
  - Ensures tool execution is exclusively mediated by RepoSherpa's `ToolExecutor`.

### 14. Decoupled ToolCallHandler and GeminiClient Multi-Turn Protocol
- **Decision**: Decouple tool invocation from Gemini API communication: `ToolCallHandler` handles execution through `ToolExecutor` and output sanitization, while `GeminiClient` handles SDK contents construction and network requests.
- **Reasoning**:
  - *Single Responsibility*: Keeps the agent execution layer independent from vendor-specific SDK classes.
  - *Prevents Circular Dependencies*: `ToolCallHandler` does not import SDK network classes, and `GeminiClient` does not import execution engines. Both communicate via standard Pydantic models (`FunctionCallRequest`, `FunctionResponseData`).
  - *Future-Proofing*: Facilitates swapping or adding additional LLM providers without rewriting tool execution logic.

### 15. Coordinator-Only AgentController with Loop Budget & History Delegation
- **Decision**: Keep `AgentController` strictly as a pure coordinator over injected `GeminiClient`, `ToolRegistry`, and `ToolCallHandler` instances, delegating SDK turn accumulation to `GeminiClient` and tool safety to `ToolCallHandler`.
- **Reasoning**:
  - *Zero SDK Leakage*: `AgentController` has no dependency on `google.genai.types`.
  - *Deterministic Control*: Enforces `max_iterations`, state transitions (`PENDING` -> `RUNNING` -> `COMPLETED` / `FAILED`), and secret redaction cleanly in pure Python.
  - *Composable Evolution*: Future additions (context window pruning, SQLite checkpointing, repository AST tools) can plug into the controller without rewriting the core loop.

---

## Implementation Log

### Milestone 0: Initial Project Setup and Architecture Documentation
- **Date**: 2026-11-04
- **What was implemented**:
  - Established project directory hierarchy across `backend/`, `frontend/`, and `docs/`.
  - Created modular backend package initialization files (`__init__.py`) under `backend/app/` and sub-packages (`api/routes`, `api/schemas`, `agent`, `llm`, `tools`, `repository`, `storage`, `core`) and `backend/tests/`.
  - Created initial documentation files (`README.md`, `docs/architecture.md`, `learning_log.md`, `frontend/README.md`).
  - Configured environment template (`backend/.env.example`) and initial `.gitignore`.
  - Created `LICENSE` (MIT).
- **Files created or modified**:
  - `backend/app/**/__init__.py`
  - `backend/tests/__init__.py`
  - `backend/.env.example`
  - `frontend/README.md`
  - `docs/architecture.md`
  - `learning_log.md`
  - `README.md`
  - `.gitignore`
  - `LICENSE`
- **How it works**:
  - Establishes a clean, consistent codebase foundation ready for incremental implementation without premature coupling.
- **Problems encountered**:
  - Balancing structure vs. premature implementation.
- **How those problems were resolved**:
  - Restricted Python files strictly to package `__init__.py` initializers, deferring module implementations.
- **Key takeaways**:
  - Defining clear architectural boundaries early prevents leaky abstractions later.

### Milestone 1: Phase 1, Step 1 — Environment Setup and Agent Foundation
- **Date**: 2026-11-04
- **What was implemented**:
  - Created isolated Python 3.12.10 virtual environment in `backend/.venv`.
  - Upgraded pip to v26.3.
  - Installed initial dependencies inside the virtual environment: `python-dotenv` (1.2.4), `pydantic` (2.14.2), `pytest` (9.2.0).
  - Updated `backend/requirements.txt` to strictly specify the initial dependency set.
  - Scaffolded initial agent engine module files with architecture docstrings in `backend/app/agent/`: `controller.py`, `state.py`, `executor.py`, `context.py`.
  - Updated `.gitignore` to explicitly ignore `backend/.venv/` while ensuring `.env.example` is tracked.
  - Verified Python, pip, package list, and pytest versions inside `.venv`.
- **Files created or modified**:
  - `backend/.venv/` (directory created)
  - `backend/requirements.txt` (modified)
  - `backend/app/agent/controller.py` (created)
  - `backend/app/agent/state.py` (created)
  - `backend/app/agent/executor.py` (created)
  - `backend/app/agent/context.py` (created)
  - `.gitignore` (modified)
  - `learning_log.md` (modified)
- **How it works**:
  - Isolates Python packages from global/system environments, providing a clean execution environment for agent development.
  - Agent engine modules provide architectural entry points with docstrings explaining their roles before logic is written.
- **Problems encountered**:
  - Standard sandbox mode could not access the Windows Store execution alias for Python due to OS reparse point permission boundaries.
- **How those problems were resolved**:
  - Located the underlying Python 3.12 installation and created the virtual environment directly with BypassSandbox mode, ensuring `backend/.venv/Scripts/python.exe` operates independently.
- **Key takeaways**:
  - Keep dependency sets minimal; only install what is actively used in the current development step.
  - Define module responsibilities and docstrings before writing functional code.

### Milestone 2: Phase 1, Step 2A — Implement Agent State Model
- **Date**: 2026-11-04
- **What was implemented**:
  - Implemented `AgentStatus` enum with lifecycle values: `PENDING`, `RUNNING`, `COMPLETED`, `FAILED`.
  - Implemented `AgentState` Pydantic model in `backend/app/agent/state.py`.
  - Exported `AgentState` and `AgentStatus` in `backend/app/agent/__init__.py`.
  - Created and executed unit test suite `backend/tests/test_agent_state.py` covering model creation, field defaults, mutable list isolation, status transitions, optional final answers, and Pydantic validation.
- **Files created or modified**:
  - `backend/app/agent/state.py` (modified: implemented `AgentStatus` & `AgentState`)
  - `backend/app/agent/__init__.py` (modified: exported state symbols)
  - `backend/tests/test_agent_state.py` (created: 7 unit tests)
  - `learning_log.md` (modified: documented state concepts, decisions, and log)
- **How it works**:
  - Serves as the central data structure tracking an agent investigation session.
  - Pydantic validates required inputs (`session_id`, `repository_id`, `user_query`) and provides safe default instances for lists (`observations`, `tool_history`) via `default_factory=list`.
- **Problems encountered**:
  - None during implementation. Tests executed cleanly with all 7 passing.
- **How those problems were resolved**:
  - Executed tests using the virtual environment's pytest binary with `PYTHONPATH=backend`.
- **Key takeaways**:
  - Modeling the state explicitly before implementing controllers or executors ensures clear contracts and prevents mutable default reference bugs.

### Milestone 3: Phase 1, Step 2B — Design and Implement Tool Registry
- **Date**: 2026-11-04
- **What was implemented**:
  - Implemented `Tool` Pydantic model (`name`, `description`, `parameter_schema`, `func`) with validation in `backend/app/tools/registry.py`.
  - Implemented `ToolRegistry` class supporting `register()`, `get()`, `get_tool()`, `list_tools()`, `list_tool_names()`, duplicate rejection, and absence handling.
  - Exported symbols in `backend/app/tools/__init__.py`.
  - Created unit test suite `backend/tests/test_tool_registry.py` (7 tests, all passing).
- **Files created or modified**:
  - `backend/app/tools/registry.py` (created)
  - `backend/app/tools/__init__.py` (modified: exported `Tool` and `ToolRegistry`)
  - `backend/tests/test_tool_registry.py` (created)
  - `learning_log.md` (modified: documented Tool Registry concepts, decisions, and log)
- **How it works**:
  - Acts as an in-memory inventory of tools available to RepoSherpa.
  - Prevents duplicate tool names via `ValueError`.
  - Does not invoke the underlying callables, preserving total passivity during registration and metadata retrieval.
- **Problems encountered**:
  - None.
- **How those problems were resolved**:
  - Verified test suite with virtual environment pytest runner (14 total passing tests).
- **Key takeaways**:
  - Separating tool declaration (the registry) from tool dispatch/execution (the executor) keeps the catalog passive, safe, and testable in isolation.

### Milestone 4: Phase 1, Step 2C — Implement Tool Executor
- **Date**: 2026-11-04
- **What was implemented**:
  - Implemented `ToolExecutionResult` Pydantic model (`tool_name`, `success`, `output`, `error`) in `backend/app/tools/executor.py`.
  - Implemented `ToolExecutor` class with `execute(tool_name, arguments)` method.
  - Signature validation with `inspect.signature` checking parameter bounds, required arguments, and unexpected inputs before invocation.
  - Enforced runtime isolation: catches any exceptions thrown by tool callables, returning a structured failure result instead of allowing the application to crash.
  - Exported `ToolExecutionResult` and `ToolExecutor` in `backend/app/tools/__init__.py`.
  - Created unit test suite `backend/tests/test_tool_executor.py` with 9 passing tests (23 total passing project tests).
- **Files created or modified**:
  - `backend/app/tools/executor.py` (created)
  - `backend/app/tools/__init__.py` (modified: exported `ToolExecutionResult` and `ToolExecutor`)
  - `backend/tests/test_tool_executor.py` (created)
  - `learning_log.md` (modified: documented executor concepts, decisions, and log)
- **How it works**:
  - Accepts tool name and argument dictionary, retrieves the tool from the registry, validates signature parameters, invokes the function safely, and packages the result into `ToolExecutionResult`.
- **Problems encountered**:
  - None.
- **How those problems were resolved**:
  - Validated all 9 test scenarios with 100% pass rate.
- **Key takeaways**:
  - Encapsulating execution errors into typed result models provides the autonomous agent loop with the resilience needed to self-correct during exploration.

### Milestone 5: Phase 1, Step 3A — Gemini LLM Client Integration
- **Date**: 2026-11-04
- **What was implemented**:
  - Installed official `google-genai` SDK (`<3.0.0`, version 2.34.0) inside `backend/.venv` and pinned it in `backend/requirements.txt`.
  - Updated `backend/.env.example` with `GEMINI_API_KEY=` and `GEMINI_MODEL=gemini-3.8-flash`.
  - Created `backend/app/llm/client.py` implementing `GeminiClient` and `GeminiResponse` model.
  - Configured graceful error handling with `GeminiConfigError` for missing API keys and `GeminiClientError` for API communication issues.
  - Created standalone live verification script `backend/scripts/test_gemini_connection.py` that safely inspects API keys without exposing secrets.
  - Exported client symbols in `backend/app/llm/__init__.py`.
  - Created mocked unit test suite `backend/tests/test_gemini_client.py` (9 tests, 100% pass rate; 32 total passing project tests).
- **Files created or modified**:
  - `backend/requirements.txt` (modified: added `google-genai<3.0.0`)
  - `backend/.env.example` (modified: added `GEMINI_API_KEY` and `GEMINI_MODEL`)
  - `backend/app/llm/client.py` (created)
  - `backend/app/llm/__init__.py` (modified: exported `GeminiClient`, `GeminiResponse`, etc.)
  - `backend/scripts/test_gemini_connection.py` (created)
  - `backend/tests/test_gemini_client.py` (created)
  - `learning_log.md` (modified)
- **How it works**:
  - Encapsulates `google-genai` SDK interactions behind `GeminiClient.generate_text()`.
  - Resolves configuration from `os.environ` via `dotenv.load_dotenv()`.
  - Formats responses into `GeminiResponse(text=..., model=...)`.
  - Bypasses automatic tool execution in favor of manual function calling in future steps.
- **Problems encountered**:
  - None during implementation or testing.
- **How those problems were resolved**:
  - Mocked SDK calls in unit tests so test runs remain offline, deterministic, and fast.
- **Key takeaways**:
  - Isolating third-party LLM clients protects the core agent engine from SDK churn and maintains clean architectural boundaries.

### Milestone 6: Phase 1, Step 3B — Gemini Function Calling Interface
- **Date**: 2026-11-05
- **What was implemented**:
  - Implemented `convert_tool_to_gemini_declaration()` converting RepoSherpa `Tool` objects into Google Gen AI's `types.FunctionDeclaration`.
  - Enforced strict manual execution boundaries: Python callables (`tool.func`) are never exposed or sent to Gemini.
  - Implemented `FunctionCallRequest` Pydantic model (`name`, `arguments`, `call_id`).
  - Extended `GeminiResponse` with `function_calls` list, `has_function_calls` property, and `raw_response` preservation.
  - Implemented `GeminiClient.generate_with_tools()` sending declarations and normalizing text and function calls.
  - Exported all new models in `backend/app/llm/__init__.py`.
  - Created unit test suite `backend/tests/test_gemini_function_calling.py` covering declaration conversion, schema preservation, callable shielding, single and multiple function calls, argument dicts, error surfacing, and non-execution verification (12 tests, 100% pass rate; 44 total project tests).
- **Files created or modified**:
  - `backend/app/llm/client.py` (modified: added function calling interfaces)
  - `backend/app/llm/__init__.py` (modified: exported `FunctionCallRequest`, `convert_tool_to_gemini_declaration`)
  - `backend/tests/test_gemini_function_calling.py` (created: 12 tests)
  - `learning_log.md` (modified)
- **How it works**:
  - Converts registered tools to declarative schemas without code.
  - Requests tool calls from Gemini and parses the response without executing the callable.
  - Leaves tool execution to the upcoming agent loop and `ToolExecutor`.
- **Problems encountered**:
  - Initial mock tests produced `MagicMock` instances for `.text` which failed Pydantic string validation on `GeminiResponse`.
- **How those problems were resolved**:
  - Hardened `GeminiClient` text extraction to inspect candidate parts first, safely falling back to empty string if `.text` is non-string or None.
- **Key takeaways**:
  - Keeping function call parsing completely decoupled from function execution guarantees application control and enables rich auditing of model proposals before action is taken.

### Milestone 7: Phase 1, Step 3B Review Corrections & Hardening
- **Date**: 2026-11-05
- **What was implemented**:
  - Explicitly configured `automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)` in `GeminiClient.generate_with_tools()` to guarantee no background SDK execution occurs.
  - Verified and preserved untouched `raw_response` directly on `GeminiResponse` without mutating or discarding candidate content.
  - Harmonized `tools` parameter validation: accepts any `Sequence[Tool]` while explicitly rejecting `str` and `bytes`, and enforces that every element is an instance of `Tool`.
  - Created root-level and backend-level `pytest.ini` with `testpaths` and `pythonpath` for direct test discovery and execution.
  - Added 3 unit tests in `backend/tests/test_gemini_function_calling.py` to verify disabled automatic calling, raw response preservation, and strict sequence/type validation (bringing suite to 15 tests, 47 total project tests).
- **Files created or modified**:
  - `backend/app/llm/client.py` (modified: added `AutomaticFunctionCallingConfig(disable=True)`, hardened `Sequence[Tool]` validation)
  - `backend/tests/test_gemini_function_calling.py` (modified: added 3 verification unit tests)
  - `pytest.ini` (created: root-level pytest configuration)
  - `backend/pytest.ini` (created: backend-level pytest configuration)
  - `learning_log.md` (modified)
- **How it works**:
  - Guarantees zero automatic tool execution at the SDK configuration layer.
  - Keeps static annotations and runtime checks strictly aligned.
- **Problems encountered**:
  - Running pytest without path configuration collected standalone connection script `test_gemini_connection.py`.
- **How those problems were resolved**:
  - Defined explicit `testpaths` and `pythonpath` in `pytest.ini`.
- **Key takeaways**:
  - Layered defense (never sending callables + explicitly configuring `disable=True`) provides ironclad execution control in autonomous agent architectures.

### Milestone 8: Phase 1, Stage B — Connect Gemini Function Calling to ToolExecutor
- **Date**: 2026-11-05
- **What was implemented**:
  - Implemented `ToolCallHandler` in `backend/app/agent/tool_handler.py` with injected `ToolExecutor`.
  - Mediated all Gemini function-call requests sequentially through `ToolExecutor.execute()`.
  - Implemented `safe_json_serialize()` converting complex outputs (Paths, Sets, Pydantic models, binary data, dataclasses) into JSON-compatible formats while guarding against circular references.
  - Implemented `sanitize_string()` to redact API keys and secrets from tool outputs and error strings.
  - Implemented `FunctionResponseData` Pydantic model (`name`, `response`, `call_id`, `execution_result`).
  - Implemented `GeminiClient.send_function_responses()` assembling multi-turn context: user prompt turn, model call turn (from `raw_response`), and user tool response turn with `types.FunctionResponse`.
  - Retained tool declarations in follow-up calls and enforced `automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True)`.
  - Created comprehensive test suite `backend/tests/test_tool_handler.py` (16 tests, 100% pass rate; 63 total project tests).
  - Created runnable demonstration script `backend/scripts/demo_round_trip.py` verifying full mocked round-trip flow from simulated function call to follow-up answer.
- **Files created or modified**:
  - `backend/app/agent/tool_handler.py` (created: `ToolCallHandler`, `safe_json_serialize`, `sanitize_string`)
  - `backend/app/agent/__init__.py` (modified: exported `ToolCallHandler`)
  - `backend/app/llm/client.py` (modified: added `FunctionResponseData`, `GeminiResponse.prompt`, `send_function_responses`, `_normalize_response`)
  - `backend/app/llm/__init__.py` (modified: exported `FunctionResponseData`)
  - `backend/tests/test_tool_handler.py` (created: 16 tests)
  - `backend/scripts/demo_round_trip.py` (created: offline round-trip demonstration)
  - `learning_log.md` (modified)
- **How it works**:
  - Gemini function calls are passed to `ToolCallHandler.handle_tool_call()`.
  - `ToolCallHandler` dispatches each call strictly through `ToolExecutor`, validating parameters and isolating exceptions.
  - Successful outputs become `{"output": ...}` and failures become `{"error": ...}`.
  - `GeminiClient.send_function_responses()` takes previous response's untouched `raw_response` and tool responses, assembling the complete 3-turn sequence for Gemini.
- **Problems encountered**:
  - Arbitrary objects (sets, Path, binary, dataclasses) or circular references returned by tools could cause JSON serialization exceptions or infinite recursion when sending to Gemini.
- **How those problems were resolved**:
  - Built `safe_json_serialize` with visited set tracking and standard type coercions, verified through targeted unit tests.
- **Key takeaways**:
  - Keeping tool execution in `ToolExecutor` and multi-turn protocol formatting in `GeminiClient` maintains clean architectural boundaries and prevents circular imports.

### Milestone 9: Phase 1, Step 4 — Agent Controller Execution Loop
- **Date**: 2026-12-02
- **What was implemented**:
  - Implemented `AgentController` in `backend/app/agent/controller.py` coordinating `AgentState`, `GeminiClient`, `ToolRegistry`, and `ToolCallHandler` via constructor dependency injection.
  - Implemented `create_initial_state()` and `run()` managing `PENDING -> RUNNING -> COMPLETED | FAILED` lifecycle transitions.
  - Implemented the iterative multi-turn loop handling single, multiple, and sequential tool calls, recording sanitized `observations` and `tool_history`, incrementing `iteration`, and feeding tool results (including tool errors) back to Gemini.
  - Completed `GeminiClient` multi-turn history accumulation via `GeminiResponse.conversation_history` so multi-round tool calls retain all prior turns (`user`, `model`, `user` function responses) without exposing SDK types to `AgentController`.
  - Enforced configurable `max_iterations` (default 10), empty response handling, and unrecoverable exception recovery with secret scrubbing.
  - Exported `AgentController` in `backend/app/agent/__init__.py`.
  - Created comprehensive test suite `backend/tests/test_agent_controller.py` (15 mocked tests; 78 total project tests).
- **Files created or modified**:
  - `backend/app/agent/controller.py` (created: `AgentController`, `DEFAULT_MAX_ITERATIONS`)
  - `backend/app/agent/__init__.py` (modified: exported `AgentController`)
  - `backend/app/llm/client.py` (modified: added `conversation_history` accumulation on `GeminiResponse` and `send_function_responses`)
  - `backend/tests/test_agent_controller.py` (created: 15 tests)
  - `learning_log.md` (modified)
- **How it works**:
  - `run()` initializes `AgentState` (`PENDING`), sets `RUNNING`, calls `gemini_client.generate_with_tools()`, and loops while `response.has_function_calls` within `max_iterations`.
  - Each round routes calls through `tool_handler.handle_tool_calls()`, updates `state.observations`, `state.tool_history`, and `state.iteration`, and continues via `gemini_client.send_function_responses()`.
- **Problems encountered**:
  - Inspecting `GeminiClient.send_function_responses()` showed it previously rebuilt only `[user_turn, model_content, tool_turn]`, which would drop earlier rounds when Gemini requested sequential tools across 2+ iterations.
- **How those problems were resolved**:
  - Added `conversation_history` tracking directly inside `GeminiResponse` and `GeminiClient` while preserving backwards compatibility with existing single-turn tests.
- **Key takeaways**:
  - Mocked unit/integration tests verify the controller's loop, boundaries, and state transitions deterministically; live Gemini API multi-turn behavior, repository scanning, Tree-sitter AST tools, SQLite persistence, context pruning, and FastAPI routes remain planned for upcoming milestones.

---

## Open Questions and Future Improvements

1. **Tree-sitter Language Grammar Management**:
   - *Question*: How should language grammar shared libraries (`.so` / `.dll`) be compiled and distributed?
   - *Consideration*: Evaluate whether to rely on pre-packaged `tree-sitter-languages` or compile select grammars (C, Python, JavaScript) dynamically during setup.
2. **Context Budgeting for Large Repositories**:
   - *Question*: When an agent investigates a call chain across 20+ files, how do we prevent the LLM context window from overflowing?
   - *Consideration*: Plan an intermediate summarization mechanism that extracts and preserves key structural facts while dropping raw source text from older inspection steps.
3. **Multi-File Call Graph Generation**:
   - *Question*: How far can Tree-sitter go in resolving cross-file symbols without a full compiler / Language Server Protocol (LSP) environment?
   - *Consideration*: Combine AST symbol declarations with project-wide lexical indexing to resolve imports and header references heuristically.
4. **Agent State Serialization & Checkpointing**:
   - *Question*: How frequently should the agent state be persisted to SQLite during an investigation?
   - *Consideration*: Persist at the completion of each step (tool call + observation) to allow graceful recovery from network interrupts or model rate limits.
5. **Full JSON Schema Validation**:
   - *Question*: When and how should full JSON Schema validation (checking types, patterns, nested structures) be applied to tool arguments?
   - *Consideration*: Introduce full JSON Schema validation when integrating external LLM function call responses in Milestone 3, building upon the existing signature validation foundation.
6. **Gemini Multi-Turn Function Response Formatting** *(Resolved in Phase 1, Stage B)*:
   - *Resolution*: Implemented `GeminiClient.send_function_responses` using `types.Part(function_response=types.FunctionResponse(name=..., response=..., id=...))` paired with the preserved `raw_response.candidates[0].content`.
