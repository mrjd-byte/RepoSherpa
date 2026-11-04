# RepoSherpa

> **Status: Under Active Development**  
> RepoSherpa is currently in the initial design and project setup phase. Core agent execution, repository indexing, APIs, and frontend interfaces are planned and have not yet been implemented.

---

## 1. Project Overview

**RepoSherpa** is an autonomous AI-powered software exploration and codebase understanding agent. It acts as an automated technical investigator for unfamiliar, large, or poorly documented code repositories.

Developers will be able to ask deep architectural and execution questions such as:
- *"How does `malloc()` work in this implementation?"*
- *"Trace the execution flow of `realloc()`."*
- *"Which functions modify block metadata?"*
- *"How are different modules connected?"*
- *"Explain the authentication flow in this application."*

Rather than relying on generic keyword searches or hallucinated guesses, RepoSherpa autonomously inspects source files, parses abstract syntax trees (ASTs), navigates call hierarchies, and synthesizes accurate, evidence-backed explanations with concrete source code citations.

---

## 2. Problem Statement

Understanding unfamiliar codebases is one of the most time-consuming challenges in software engineering. When tasked with modifying legacy systems or auditing third-party code, developers face:

- **Missing or Outdated Documentation**: Architectural diagrams and wiki pages rarely reflect the real codebase.
- **Cognitive Overload**: Tracing execution paths across deeply nested files, macros, and indirect calls requires holding massive mental context.
- **Hallucination in Generic AI Tools**: General-purpose LLM chats lack deterministic code verification and frequently invent function signatures, parameter lists, or call chains.

RepoSherpa solves this by combining the probabilistic reasoning of an LLM with deterministic code intelligence (Tree-sitter AST parsing), grounded strictly in repository evidence.

---

## 3. Core Objectives

1. **Autonomous Exploration**: Independently formulate exploration plans, choose inspection tools, and traverse source trees to answer complex code queries.
2. **Evidence-Backed Grounding**: Anchor every factual assertion to verified file paths and line ranges.
3. **Deterministic AST Intelligence**: Use language grammars to extract symbols, function scopes, and type definitions with 100% syntactical fidelity.
4. **Transparent Execution**: Provide fine-grained step-by-step traces of agent reasoning and tool invocations.
5. **Lightweight & Modular**: Avoid heavy multi-agent frameworks or complex infrastructure; run with a native Python loop and local SQLite persistence.

---

## 4. Proposed Architecture Overview

RepoSherpa is structured into six modular layers:

1. **Client Layer (React + Tailwind CSS)**: Web interface for interactive inquiry, live execution trace visualization, and code citation display.
2. **API Layer (FastAPI)**: REST endpoints and streaming protocols for session management and real-time trace streaming.
3. **Agent Engine**: A custom iterative observe-orient-decide-act loop controlling reasoning, tool dispatching, context management, and halt criteria.
4. **Repository Intelligence Layer (Tree-sitter)**: Deterministic code parsing, AST extraction, lexical search, and file traversal tools.
5. **External LLM Integration**: Model abstraction layer managing prompt construction, tool schemas, and structured response parsing.
6. **Persistence Layer (SQLite)**: Local relational store for sessions, query logs, and step-by-step execution traces.

For detailed architectural diagrams and layer communication specifications, see [docs/architecture.md](docs/architecture.md).

---

## 5. Technology Stack

- **Agent Engine & Backend**: Python 3.10+
- **API Framework**: FastAPI
- **Code Parsing & AST**: Tree-sitter
- **LLM Reasoning & Tool Calling**: Provider-agnostic LLM APIs (OpenAI-compatible)
- **Persistence & Traces**: SQLite
- **Frontend Client**: React + Tailwind CSS
- **Testing**: Pytest

---

## 6. Planned Core Capabilities

- **Natural Language Codebase Investigation**: Ask arbitrary questions about architecture, algorithms, and data structures.
- **Execution Flow Tracing**: Follow call graphs and caller/callee relationships across multiple files.
- **Syntax-Aware Symbol Navigation**: Inspect structs, classes, functions, and interfaces using precise AST nodes.
- **Evidence Citations**: Directly view referenced source code snippets alongside explanations.
- **Session Replay & Trace Inspection**: Audit the step-by-step reasoning path taken by the agent.

---

## 7. Current Development Status

- [x] Initial project directory structure established.
- [x] Architectural design and technical learning log documented.
- [x] Dependencies and environment configuration defined.
- [ ] Core SQLite models and persistence layer.
- [ ] Tree-sitter AST parsing tools.
- [ ] LLM client and tool-calling integration.
- [ ] Custom agent execution loop.
- [ ] FastAPI backend endpoints.
- [ ] React + Tailwind CSS frontend interface.

For an ongoing record of technical decisions, concepts learned, and progress milestones, refer to [learning_log.md](learning_log.md).

---

## 8. License

This project is licensed under the terms of the [MIT License](LICENSE).
