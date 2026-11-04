# RepoSherpa — System Architecture

This document outlines the high-level architecture of **RepoSherpa**, an autonomous software exploration and codebase understanding agent.

---

## 1. Architectural Philosophy

RepoSherpa follows a clean, modular monolith design. It emphasizes:

- **Separation of Reasoning and Inspection**: The agent reasoning loop is decoupled from the deterministic code parsing and repository indexing layer.
- **Evidence-Backed Grounding**: Explanations produced by the agent must cite concrete source code references (file paths, line numbers, function signatures) discovered via static AST inspection.
- **Minimal Framework Overhead**: Avoids complex multi-agent frameworks or black-box orchestration libraries (such as LangGraph). The execution loop is built directly in Python to maintain precise control over tool execution, error recovery, context management, and debugging.
- **Predictable Local Storage**: Uses a local SQLite database for sessions and execution traces, avoiding external database infrastructure or vector databases.

---

## 2. System Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientLayer["1. Client Layer (React + Tailwind CSS)"]
        UI["Web Interface"]
        ChatView["Investigation Chat"]
        TraceView["Execution Trace Viewer"]
        CodeView["Source Code Citation Viewer"]
    end

    subgraph APILayer["2. API Layer (FastAPI)"]
        Router["API Router & Endpoints"]
        Schemas["Pydantic Schemas & Validation"]
        SessionMgr["Session Coordinator"]
    end

    subgraph AgentEngine["3. Agent Engine (Custom Execution Loop)"]
        Loop["Autonomous Execution Loop"]
        ContextMgr["Context & Memory Manager"]
        ToolDispatcher["Tool Dispatcher"]
        Synthesizer["Explanation Synthesizer"]
    end

    subgraph RepoIntelligence["4. Repository Intelligence Layer"]
        ASTParser["Tree-sitter AST Parser"]
        CodeSearch["Lexical & Symbol Search"]
        GraphExplorer["Call Graph & Dependency Explorer"]
        FileInspector["File System Inspector"]
    end

    subgraph ExternalLLM["5. External LLM Integration"]
        LLMClient["LLM API Client"]
        PromptBuilder["Prompt & Tool Definition Builder"]
        ResponseParser["Structured Tool Call Parser"]
    end

    subgraph PersistenceLayer["6. Persistence Layer (SQLite)"]
        DB[(SQLite Database)]
        SessionStore["Session & Query Store"]
        TraceStore["Execution Trace & Step Log"]
    end

    %% Communication Flows
    UI <-->|"HTTP REST / Server-Sent Events"| Router
    Router --> SessionMgr
    SessionMgr --> Loop
    SessionMgr --> SessionStore

    Loop <-->|"Prompts & Structured Tool Calls"| ExternalLLM
    Loop --> ToolDispatcher
    ToolDispatcher --> RepoIntelligence
    RepoIntelligence -->|"AST Nodes, Signatures, Citations"| ToolDispatcher
    ToolDispatcher -->|"Tool Results"| Loop

    Loop -->|"Trace Steps & Tool Invocations"| TraceStore
    TraceStore --> DB
    SessionStore --> DB

    Loop --> Synthesizer
    Synthesizer -->|"Evidence-Backed Response"| Router
```

---

## 3. Layer Responsibilities & Communication

### 3.1 Client Layer
- **Components**: Web Interface, Investigation Chat, Execution Trace Viewer, Code Citation Viewer.
- **Responsibilities**:
  - Accept developer natural language inquiries regarding unfamiliar codebases.
  - Display progressive, step-by-step exploration feedback as the agent investigates files.
  - Present evidence-backed final responses with syntax-highlighted code citations, AST definitions, and file references.
- **Communication**: Communicates with the API Layer over HTTP REST endpoints and streaming protocols (e.g., Server-Sent Events or streaming HTTP chunks) for real-time investigation updates.

### 3.2 API Layer
- **Components**: API Router, Pydantic Request/Response Schemas, Session Coordinator.
- **Responsibilities**:
  - Validate client payloads and enforce strict type boundaries.
  - Manage repository investigation sessions and query lifecycles.
  - Coordinate requests between the client, the Agent Engine, and persistent storage.
  - Stream progress events and final synthesized results back to the client.
- **Communication**: Receives requests from the Client Layer; initializes and triggers the Agent Engine; queries and updates the Persistence Layer.

### 3.3 Agent Engine
- **Components**: Autonomous Execution Loop, Context & Memory Manager, Tool Dispatcher, Explanation Synthesizer.
- **Responsibilities**:
  - Implement a direct observe-orient-decide-act cycle without third-party agent orchestration frameworks.
  - Determine which repository exploration tools to run based on model decisions.
  - Maintain context window efficiency by pruning redundant exploration steps and summarizing intermediate findings.
  - Enforce halt criteria (e.g., maximum iterations, sufficient evidence gathered, or dead-end detection).
  - Synthesize collected code references into a cohesive, evidence-backed answer.
- **Communication**: Dispatches prompts and receives tool-call decisions from the External LLM Integration; invokes inspection tools provided by the Repository Intelligence Layer; logs execution steps into the Persistence Layer.

### 3.4 Repository Intelligence Layer
- **Components**: Tree-sitter AST Parser, Lexical & Symbol Search, Call Graph & Dependency Explorer, File System Inspector.
- **Responsibilities**:
  - Perform static, deterministic source code parsing across multiple programming languages using Tree-sitter.
  - Extract function definitions, class declarations, type definitions, and call hierarchies.
  - Locate symbol definitions and references across source trees.
  - Provide structured code excerpts with precise file and line number coordinates to avoid hallucinated citations.
- **Communication**: Exposed as deterministic callable tools consumed directly by the Agent Engine's Tool Dispatcher.

### 3.5 External LLM Integration
- **Components**: LLM API Client, Prompt & Tool Definition Builder, Structured Tool Call Parser.
- **Responsibilities**:
  - Abstract communication with model providers (e.g., OpenAI-compatible APIs).
  - Format system prompts, repository schemas, and tool definitions into provider-compliant specifications.
  - Parse tool invocation arguments and handle API retries, rate limits, and network errors.
- **Communication**: Invoked synchronously or asynchronously by the Agent Engine over HTTPS.

### 3.6 Persistence Layer
- **Components**: SQLite Database, Session Store, Execution Trace Store.
- **Responsibilities**:
  - Maintain session metadata, historical inquiries, and synthesized answers.
  - Record fine-grained execution traces: prompt states, model decisions, tool invocations, inputs, and outputs.
  - Enable inspection, debugging, and post-investigation audits of the agent's reasoning path.
- **Communication**: Accessed by the API Layer for session retrieval and by the Agent Engine for real-time execution logging.

---

## 4. End-to-End Investigation Lifecycle

1. **Query Submission**: A developer submits a query (e.g., *"Trace the execution flow of realloc()"*) through the Client Layer.
2. **Session Initialization**: The API Layer validates the request, records a new session record in SQLite, and starts an agent execution task.
3. **Reasoning & Tool Selection**: The Agent Engine constructs the prompt with tool definitions and queries the External LLM.
4. **Deterministic Code Inspection**: The LLM requests tools (e.g., `find_symbol_definition`, `search_code`, `get_ast_outline`). The Tool Dispatcher executes them against the Repository Intelligence Layer using Tree-sitter.
5. **Trace Logging**: Each tool invocation and its structured result are saved to SQLite and streamed to the Client Layer.
6. **Iterative Exploration**: The loop repeats, traversing function calls, imports, and struct definitions until sufficient evidence is gathered.
7. **Synthesis**: The Agent Engine prompts the LLM to synthesize the final explanation, citing specific files and line numbers.
8. **Delivery**: The API Layer delivers the finalized response to the Client Layer for display.

