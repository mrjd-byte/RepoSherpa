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

### Planned Technologies (Not Yet Installed / Implemented)

| Technology | Purpose in RepoSherpa | Status |
| :--- | :--- | :--- |
| **FastAPI** | High-performance asynchronous REST and streaming API layer | *Planned (Milestone 5)* |
| **Uvicorn** | ASGI web server implementation for FastAPI | *Planned (Milestone 5)* |
| **Tree-sitter** | Concrete syntax tree (CST) and abstract syntax tree (AST) multi-language parsing | *Planned (Milestone 2)* |
| **LLM Provider API / HTTP Client** | Probabilistic reasoning, plan generation, and tool-call selection | *Planned (Milestone 3)* |
| **SQLite (sqlite3)** | Persistent session storage, query history, and execution trace logging | *Planned (Milestone 1 Core Storage)* |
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
- [ ] **Phase 1, Step 2: Agent State & Context Schema Modeling** *(Planned)*
  - Model agent execution states, investigation goals, intermediate observations, and history with Pydantic.
  - Define context window management and token budget abstractions.
- [ ] **Phase 1, Step 3: Tool Execution & Dispatch Mechanism** *(Planned)*
  - Define tool invocation protocols, error handling boundaries, and execution results.
- [ ] **Phase 1, Step 4: Autonomous Agent Controller Loop** *(Planned)*
  - Implement native Python observe-orient-decide-act loop with halt condition evaluation.
- [ ] **Milestone 2: Repository Intelligence Layer & Tree-sitter Parser** *(Planned)*
  - Multi-language AST parsing and node extraction.
  - Symbol search, function outline generation, and line-level reference extraction.
- [ ] **Milestone 3: External LLM Integration & Structured Tool Protocols** *(Planned)*
  - Provider-agnostic LLM client wrapper with structured tool definition generation.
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
- **How we plan to implement it**: `backend/app/agent/state.py` and `backend/app/agent/context.py` will use Pydantic models to represent step records, tool call requests, code observations, and agent memory state before passing them to the execution loop.
- **Important technical observations**: Using Pydantic enables bidirectional safety: validating LLM tool calls coming into the agent, and generating accurate OpenAI-compatible function calling schemas going out to the model.

### 6. Automated Testing Framework with Pytest
- **What it means**: An idiomatic, extensible Python testing framework supporting simple assertions, test discovery, fixtures, and parameterized testing without the boilerplate of standard `unittest`.
- **Why it is needed in RepoSherpa**: Building an autonomous agent loop and code parsing pipeline requires rigorous regression testing. Every state transition, tool execution guard, context truncation logic, and AST query must be testable deterministically without calling expensive live LLM endpoints.
- **How it works internally**: Pytest traverses project folders matching `test_*.py` or `*_test.py` files, rewrites assert statements using AST introspection to provide detailed inspection of failed assertions, and uses dependency injection for fixtures.
- **How we plan to implement it**: `backend/tests/` will house unit tests for the agent state machine, tool executors, and repository parsing modules, executed via the virtual environment's `pytest` runner.
- **Important technical observations**: Keeping Pytest installed early ensures that test-driven development can be practiced as soon as we implement `state.py` and `controller.py`.

### 7. Minimalist Dependency Scaffolding (Just-In-Time Dependencies)
- **What it means**: The discipline of only installing packages when an immediate, verified architectural need exists, rather than importing broad, speculative frameworks upfront.
- **Why it is needed in RepoSherpa**: Prematurely adding libraries like LangChain, LangGraph, ChromaDB, or heavy vector engines introduces massive dependency graphs (often 100+ transitive packages), slows environment builds, obfuscates execution tracing, and commits the project to framework opinions before the fundamental agent mechanics are mastered.
- **How we implemented it**: Restricted Phase 1, Step 1 dependencies to only three packages: `python-dotenv`, `pydantic`, and `pytest`.
- **Important technical observations**: Fewer dependencies mean faster CI/CD runs, zero unneeded binary compilations, easier debugging, and full understanding of every line of code running in the agent loop.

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

### 6. Minimal Baseline Dependencies (`python-dotenv`, `pydantic`, `pytest`)
- **Decision**: Restrict initial installation strictly to `python-dotenv`, `pydantic`, and `pytest`.
- **Reasoning**:
  - *Purpose-Driven Engineering*: Every dependency must justify its presence. We need environment configuration (`python-dotenv`), schema modeling for agent state (`pydantic`), and a testing suite (`pytest`). All other libraries (FastAPI, Tree-sitter, HTTP clients) will be introduced in subsequent steps when their implementations begin.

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
