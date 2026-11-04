# RepoSherpa — Learning Log

## Project Objective

Developers frequently encounter large, unfamiliar codebases where documentation is missing, outdated, or incomplete. Answering fundamental questions such as *"How does `malloc()` work in this implementation?"*, *"Trace the execution flow of `realloc()`"*, or *"Which functions modify block metadata?"* requires hours of manual code navigation, reading header files, tracking pointer indirection, and deciphering call hierarchies.

**RepoSherpa** is an autonomous software exploration and codebase understanding agent. Instead of requiring developers to manually grep and trace complex code paths, RepoSherpa autonomously investigates source files, extracts abstract syntax trees, inspects symbol definitions and cross-references, and synthesizes accurate, evidence-backed explanations with concrete file and line number citations.

---

## Technology Stack

| Technology | Purpose in RepoSherpa | Status |
| :--- | :--- | :--- |
| **Python 3.10+** | Core agent engine, execution loop, and server runtime | Selected |
| **FastAPI** | High-performance asynchronous REST and streaming API layer | Selected |
| **Tree-sitter** | Concrete syntax tree (CST) and abstract syntax tree (AST) code parsing for multi-language source code | Selected |
| **LLM API** | Probabilistic reasoning, plan generation, and tool-call selection | Selected |
| **SQLite** | Persistent session storage, query history, and execution trace logging | Selected |
| **React + Tailwind CSS** | Interactive web client for dialogue, trace visualization, and code citations | Selected |
| **Pytest** | Backend unit and integration testing suite | Selected |

---

## Development Progress

- [x] **Milestone 0: Initial Project Setup & Architecture Baseline** *(Completed: 2026-11-04)*
  - Initialized modular backend package structure (`backend/app/{api,agent,llm,tools,repository,storage,core}`).
  - Established project documentation (`README.md`, `docs/architecture.md`, `learning_log.md`).
  - Configured environment template (`backend/.env.example`) and dependencies baseline (`backend/requirements.txt`).
  - Created `.gitignore` and `LICENSE`.
- [ ] **Milestone 1: Core Configuration & SQLite Storage Layer** *(Planned)*
  - Application settings with Pydantic Settings.
  - SQLite database initialization, session models, and execution trace step schemas.
- [ ] **Milestone 2: Repository Intelligence Layer & Tree-sitter Parser** *(Planned)*
  - Multi-language AST parsing and node extraction.
  - Symbol search, function outline generation, and line-level reference extraction.
- [ ] **Milestone 3: External LLM Integration & Structured Tool Protocols** *(Planned)*
  - Provider-agnostic LLM client wrapper with structured tool definition generation.
  - Tool argument validation and serialization.
- [ ] **Milestone 4: Autonomous Agent Execution Loop** *(Planned)*
  - Custom iterative execution loop (observe-orient-decide-act).
  - Tool dispatcher, context management, halt conditions, and evidence synthesizer.
- [ ] **Milestone 5: FastAPI Routes & Streaming Endpoints** *(Planned)*
  - Session lifecycle endpoints.
  - Streaming investigation trace events to clients via Server-Sent Events or streaming responses.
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

---

## Implementation Log

### Milestone 0: Initial Project Setup and Architecture Documentation
- **Date**: 2026-11-04
- **What was implemented**:
  - Established project directory hierarchy across `backend/`, `frontend/`, and `docs/`.
  - Created modular backend package initialization files (`__init__.py`) under `backend/app/` and sub-packages (`api/routes`, `api/schemas`, `agent`, `llm`, `tools`, `repository`, `storage`, `core`) and `backend/tests/`.
  - Created `backend/requirements.txt` with foundational backend and testing dependencies.
  - Created `backend/.env.example` defining runtime configurations without secrets.
  - Created `frontend/README.md` defining planned React + Tailwind architecture and components.
  - Created `docs/architecture.md` detailing the 6 architectural layers, layer interactions, and a Mermaid diagram.
  - Created root `README.md` introducing RepoSherpa, the problem statement, technology stack, and project status.
  - Configured comprehensive `.gitignore` protecting virtual environments, caches, secrets, and database files.
  - Created `LICENSE` (MIT).
  - Established this `learning_log.md` file.
- **Files created or modified**:
  - `backend/app/__init__.py`
  - `backend/app/api/__init__.py`
  - `backend/app/api/routes/__init__.py`
  - `backend/app/api/schemas/__init__.py`
  - `backend/app/agent/__init__.py`
  - `backend/app/llm/__init__.py`
  - `backend/app/tools/__init__.py`
  - `backend/app/repository/__init__.py`
  - `backend/app/storage/__init__.py`
  - `backend/app/core/__init__.py`
  - `backend/tests/__init__.py`
  - `backend/requirements.txt`
  - `backend/.env.example`
  - `frontend/README.md`
  - `docs/architecture.md`
  - `learning_log.md`
  - `README.md`
  - `.gitignore`
  - `LICENSE`
- **How it works**:
  - Establishes a clean, consistent codebase foundation ready for incremental implementation of individual subsystems without premature coupling or bloated dependencies.
- **Problems encountered**:
  - *Balancing Structure vs. Premature Implementation*: Need to set up package folders without adding dummy mock modules or unapproved frameworks.
- **How those problems were resolved**:
  - Restricted Python files strictly to package `__init__.py` initializers, leaving module implementation to subsequent, focused milestones.
- **Key takeaways**:
  - Defining clear architectural boundaries early prevents leaky abstractions later.
  - Maintaining an active technical journal ensures that design rationale is captured in real time.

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

