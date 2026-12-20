---
name: ai-intelligence-design
description: Design document for SkillVault AI and Repository Intelligence workstream (feat/ai-intelligence)
---

# Design Document: AI & Repository Intelligence Workstream (`feat/ai-intelligence`)

## 1. Intent and Why
Implements the core backend intelligence engine for SkillVault. It ingests real GitHub repositories, coordinates Amazon Bedrock models and Strands Agents SDK to analyze code contributions and architecture, extracts verifiable competencies with exact code references (file paths, line ranges, commit SHAs), validates evidence against repository state, and ensures robust AI security (prompt injection defense, secret redaction, schema validation).

## 2. Goals, Non-Goals, Anti-Goals
- **Goals:**
  - Robust GitHub REST API integration for repository, commit, and file ingestion.
  - Amazon Bedrock client wrapper with structured output validation (Pydantic).
  - Strands Agents SDK orchestration for Supervisor, Repository, Contribution, Competency, and Evidence Validation agents.
  - Secure asynchronous job processing for repository analysis.
  - Comprehensive unit and integration test coverage.
- **Non-Goals:**
  - Frontend React components (owned by Member 1).
  - Adaptive interview engine and practical assessment execution (owned by Member 3).
  - FastAPI main application routing setup and DynamoDB core persistence schemas (coordinated with Member 4).

## 3. Approaches Considered
- **Approach 1 (Monolithic prompt evaluation):** Send the entire repo as a single prompt to Bedrock. (Rejected: Token limits, poor attribution accuracy, high failure rate on large repos).
- **Approach 2 (Multi-agent Strands orchestration with modular analyzers):** Coordinate specialized agents (Repository Agent, Contribution Agent, Competency Agent, Evidence Validation Agent) via Strons/Bedrock with structured JSON outputs and deterministic validation. (Selected: Highly accurate, traceable to exact file lines, aligns with master spec).

## 4. Architecture & Components
- `backend/agents/`: Strands agent definitions & supervisor coordination.
- `backend/repositories/`: GitHub API client & repository ingestion/snapshot manager.
- `backend/security/`: AI security, prompt injection defense, secret redaction, and evidence validation.
- `backend/jobs/`: Asynchronous job runner & state manager.
- `tests/`: Comprehensive unit tests for ingestion, agent analysis, validation, and security.

## 5. Builder Check & Sign-off
Approved as per master specification P0 requirements.
