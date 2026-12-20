# Architecture

## Overview

```mermaid
flowchart LR
  U[Candidate / reviewer] --> F[Next.js frontend and BFF]
  F --> A[FastAPI API]
  F --> C[AWS Cognito]
  A --> D[(DynamoDB)]
  A --> Q[AWS SQS]
  Q --> W[Bounded analysis worker]
  W --> G[GitHub API: pinned snapshot]
  G --> V[Redaction and input controls]
  V --> S[Strands agent orchestration]
  S --> B[Amazon Bedrock Mantle]
  S --> E[Evidence validation]
  E --> D
  W --> O[S3 artifacts]
  D --> A
```

The frontend is an editorial, evidence-first workspace. FastAPI is the authoritative API; Cognito provides authentication and the BFF retains server-side session control. Analysis is asynchronous. DynamoDB stores durable records, SQS carries job messages, and S3 is intended for artifacts. AWS resources must be provisioned before the preview backend starts. The legacy in-memory intelligence router is not the canonical deployment API.

## Evidence pipeline

Resolve repository metadata and default branch, pin the commit, enumerate the tree and read bounded eligible blobs. Redact secrets and handle repository contents as untrusted data. Strands orchestrates model-backed extraction and synthesis through Bedrock Mantle. Validate structured output, discard invalid file/line references, associate reports with the immutable commit, mark unsupported attribution unknown and keep competence claims provisional.

The source is inspected statically, not executed. A line-range check establishes that the referenced location exists; it does not automatically prove the semantic claim or candidate authorship. Human review and defensible assessments are still required.

## Assessment boundaries

Ankita's private verification service implements assessment/interview concepts separately from the canonical API. Full persistent owner-bound assessment sessions, completed worker registrations and public projections need further integration. The final UX is not verified on the hosted deployment.

## Deployment boundary

The present Render preview uses free web compute for the frontend and an API with a co-located bounded worker. This avoids a paid independent worker but does not provide always-on processing. SQS permits durable queued work when provisioned; sleeping/restarting compute can delay work. Production requires dedicated resilient infrastructure, monitoring, deployment validation and security review.

See [deployment](DEPLOYMENT.md), [security](SECURITY.md) and [AWS integration](docs/AWS_INTEGRATION.md).
