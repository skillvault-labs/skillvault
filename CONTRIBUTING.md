# Contributing

Use separate, narrowly scoped branches and reviewable pull requests.

| Workstream | Branch |
|---|---|
| Frontend | feat/frontend-portfolio |
| AI | feat/ai-intelligence / fix/ai-strands-integration |
| Verification | feat/skill-verification |
| Backend | feat/backend-infrastructure |
| Integrated preview | deploy/render-preview |

Start new changes from the agreed integration branch. Pull before branching, do not force-push shared history, and do not add unrelated generated assets. Maintain API contracts and dependency versions. Coordinate any change to authentication, persistence, job payloads or environment keys with other workstreams.

Before creating a PR: run relevant tests, check Ruff/typecheck/build where applicable, export OpenAPI when the API changes, review diffs for credentials and private data, document live-service dependencies and clearly label unverified paths. Never modify assertions merely to hide service failures. Keep external-service tests opt-in and fail them honestly when enabled.

See [testing](TESTING.md). Reviewers should verify the security boundary and requested behavior, not only the number of passing tests.
