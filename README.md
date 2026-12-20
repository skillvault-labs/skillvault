<div align="center">

# SkillVault

**Prove what you know. Not what you claim.**

AI-powered, evidence-based technical skill verification for students and developers.

Built for **AWS Winter Hacks 2026**.

![AWS Bedrock](https://img.shields.io/badge/AWS-Bedrock-FF9900?logo=amazonwebservices&logoColor=white)
![Strands Agents](https://img.shields.io/badge/AI-Strands%20Agents-7C3AED)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)

[How it works](#how-it-works) · [Architecture](#architecture) · [Getting started](#getting-started) · [Deployment](#deployment) · [Team](#team)

</div>

## The problem

A résumé can list a dozen technologies, and a GitHub repository can contain thousands of lines of code. Neither alone tells a reviewer which skills the developer understands, what they contributed, or whether they can apply those skills independently.

In an era of AI-assisted development, the ability to explain and defend engineering decisions matters more than simply having code to show.

## Our solution

SkillVault turns a public GitHub project into a technical competency record grounded in an immutable repository snapshot. Instead of accepting self-reported claims, it connects proposed skills to actual source files and line ranges. Its verification workstream adds repository-grounded project-defence interviews, practical assessments and a transparent scoring policy.

The goal is a portfolio that shows **what you built, the evidence behind each skill, and what you can demonstrate** — without treating AI assistance as misconduct or repository ownership as proof of authorship.

## How it works

| Step | What happens |
| --- | --- |
| 1. Import | Sign in and submit a public GitHub repository URL. |
| 2. Pin | Resolve the actual default branch and immutable commit SHA, then retrieve a bounded source snapshot. |
| 3. Analyse | Two Strands agents use Amazon Bedrock to analyse architecture and propose technical competencies with source evidence. |
| 4. Validate | Validate evidence deterministically against file paths, line ranges and the pinned snapshot. Unsupported evidence stays provisional or insufficient. |
| 5. Defend | The verification module generates contextual interviews and static practical assessment tasks. Integration with the hosted worker is still in progress. |
| 6. Present | Inspect repository evidence, competency records and job progress in the dashboard. Portfolio sharing has backend support; the public frontend sharing flow is unfinished. |

## Features

- **Repository intelligence:** public GitHub import, nested source-file discovery, commit-pinned evidence, architecture analysis and competency extraction.
- **Explainable evidence:** links to exact GitHub files, line ranges and commit hashes; source validation and explicit attribution uncertainty.
- **Asynchronous processing:** SQS-backed jobs, DynamoDB job state, retries, job polling and dead-letter queue support.
- **Candidate workspace:** registration, sign-in, onboarding, repository detail views, dashboard and verification screens.
- **Verification module:** adaptive project-defence interviews, static practical assessment tasks, structured rubrics and missingness-aware scoring.
- **Privacy and security:** Cognito authentication, role-based access control, owner checks, server-side session cookies, request limits, secret redaction and audit records.

### Scoring policy

The verification module defines a deterministic weighted policy rather than asking an LLM to calculate the final skill score.

| Dimension | Weight |
| --- | ---: |
| Repository evidence | 25% |
| Practical assessment | 30% |
| Project defence interview | 25% |
| Individual contribution | 10% |
| Engineering quality | 10% |
| **Total** | **100%** |

Missing dimensions are tracked as missing, not silently assigned zero. The module requires linked evidence, all critical dimensions, at least 80% evidence coverage and a score of at least 70 for its verified status. Repository analysis alone is provisional. These thresholds are project policy, not empirically calibrated hiring criteria.

## Architecture

```mermaid
flowchart TD
    U["Candidate"] --> UI["Next.js / React"]
    UI --> BFF["Server-side BFF"]
    BFF --> C["Amazon Cognito"]
    BFF --> API["FastAPI"]
    API --> DB["Amazon DynamoDB"]
    API --> Q["Amazon SQS"]
    Q --> W["Analysis worker"]
    Q -. failed jobs .-> DLQ["Dead-letter queue"]
    W --> GH["GitHub API / pinned snapshot"]
    GH --> AI["Strands Agents"]
    AI --> BR["Amazon Bedrock"]
    AI --> V["Deterministic evidence validation"]
    V --> DB
    API --> S3["Amazon S3 artifacts"]
```

The diagram describes the repository-analysis path and configured infrastructure. The full assessment, interview-grading and portfolio-export worker integration is not complete.

### Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 15, React, TypeScript, Tailwind CSS, TanStack Query |
| Backend | Python 3.12, FastAPI, Pydantic, boto3 |
| AI | Amazon Bedrock Mantle Responses API, Strands Agents SDK, `openai.gpt-oss-120b` default model |
| Repository data | GitHub REST API and commit-pinned blobs |
| Authentication | Amazon Cognito, JWT verification, role-based access control |
| Persistence | Amazon DynamoDB single-table design |
| Background jobs | Amazon SQS and dead-letter queue |
| Artifacts | Amazon S3 |
| Infrastructure | AWS CloudFormation/SAM templates, Docker, LocalStack, Render preview blueprint |
| Testing / CI | pytest, Moto, Ruff, GitHub Actions and OpenAPI contract checks |

## Repository structure

```text
skillvault/
├── frontend/               # Next.js application and server-side BFF
├── backend/
│   ├── agents/             # Bedrock client and Strands orchestration
│   ├── api/                # Authenticated REST API routes
│   ├── auth/               # Cognito JWTs and access policies
│   ├── db/                 # DynamoDB persistence
│   ├── jobs/               # SQS queue, worker and state machine
│   ├── repositories/       # GitHub client
│   ├── security/           # Input validation and security middleware
│   └── verification/       # Interview, assessment and scoring modules
├── infra/                  # AWS infrastructure templates
├── docs/                   # Architecture, contracts and integration guides
├── scripts/                # OpenAPI export and live AI checks
├── tests/                  # Backend, security and AI tests
├── docker-compose.yml      # Local service configuration
└── render.yaml             # Hackathon hosting blueprint
```

## Getting started

### Prerequisites

- Python 3.12+
- Node.js 22 and npm
- Docker and Docker Compose for local AWS emulation, or configured AWS resources
- An authorised Bedrock API key for live AI analysis (inference may incur charges)

```bash
git clone https://github.com/skillvault-labs/skillvault.git
cd skillvault
```

### 1. Start local AWS dependencies

```bash
docker compose up -d dynamodb-local localstack
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

Create local resources using the repository's canonical table schema and explicit emulator endpoints. Run once after the emulators are available:

```bash
python - <<'PY'
import boto3
from backend.db.dynamodb import table_schema_definition

local = dict(region_name="us-east-1", aws_access_key_id="local",
             aws_secret_access_key="local")
db = boto3.client("dynamodb", endpoint_url="http://localhost:8001", **local)
if "SkillVaultTable" not in db.list_tables()["TableNames"]:
    db.create_table(**table_schema_definition("SkillVaultTable"))
    db.get_waiter("table_exists").wait(TableName="SkillVaultTable")
sqs = boto3.client("sqs", endpoint_url="http://localhost:4566", **local)
for name in ("skillvault-jobs", "skillvault-jobs-dlq"):
    sqs.create_queue(QueueName=name, Attributes={"VisibilityTimeout": "1800"})
s3 = boto3.client("s3", endpoint_url="http://localhost:4566", **local)
if not any(b["Name"] == "skillvault-artifacts-local" for b in s3.list_buckets()["Buckets"]):
    s3.create_bucket(Bucket="skillvault-artifacts-local")
PY
```

Start the backend and worker. Supply the Bedrock token securely in your shell or an untracked `.env` file if you want live analysis; Docker Compose passes it to the worker. Without it, live inference is not available.

```bash
docker compose up --build -d api worker
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

Check that both DynamoDB and SQS dependency statuses are `ok`. The local database runs in memory, so stopping its container can discard records.

### 2. Start the frontend

```bash
cd frontend
cp .env.example .env.local
npm ci
```

For local development only, set the following in `frontend/.env.local` to match the Docker Compose backend:

```dotenv
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_SITE_URL=http://localhost:3000
NEXT_PUBLIC_USE_MOCKS=false
SKILLVAULT_DEV_AUTH=true
DEV_JWT_SECRET=local-dev-only-change-me-32-bytes-minimum
```

```bash
npm run dev
```

Open **http://localhost:3000**. The local API documentation is available at **http://localhost:8000/docs**.

Development authentication is deliberately disabled for production. Never reuse the example dev secret in a hosted environment.

### Configuration

See [backend environment template](.env.example) and [frontend environment template](frontend/.env.example) for all settings.

| Variable | Purpose |
| --- | --- |
| `AWS_REGION` | AWS deployment / Bedrock region |
| `BEDROCK_API_MODE`, `BEDROCK_MODEL_ID` | AI provider mode and selected model |
| `AWS_BEARER_TOKEN_BEDROCK` | Secret token for live Mantle inference |
| `DYNAMODB_TABLE_NAME` | Persistent storage table |
| `SQS_JOB_QUEUE_URL`, `SQS_DLQ_URL` | Analysis queue and dead-letter queue |
| `S3_ARTIFACTS_BUCKET` | Artifact storage |
| `COGNITO_USER_POOL_ID`, `COGNITO_APP_CLIENT_ID` | Production auth |
| `GITHUB_TOKEN` | Optional GitHub API token for higher limits |
| `NEXT_PUBLIC_API_BASE_URL` | Backend URL used by the frontend BFF |

Use runtime secrets or an appropriate AWS credential provider. Never commit API keys, AWS credentials or real JWT secrets.

## Testing

From the repository root:

```bash
python -m pip install -r requirements-dev.txt
ruff check backend scripts tests
python -m pytest tests -q
python scripts/export_openapi.py
git diff --exit-code docs/contracts/openapi.yaml docs/contracts/openapi.json
```

Frontend checks:

```bash
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
```

For opt-in live AI validation, configure the Bedrock credential securely and run from the root:

```bash
SKILLVAULT_LIVE_BEDROCK=1 python -m pytest tests/test_live_bedrock.py -v
python -m scripts.verify_live_ai https://github.com/skillvault-labs/skillvault
```

Live checks can incur AWS charges. Offline tests use isolated dependencies and do not prove real AWS connectivity or hosted end-to-end functionality.

## Deployment

The repository includes a [Render Blueprint](render.yaml) for a hackathon preview and AWS templates for the supporting infrastructure.

- [Render preview deployment guide](docs/render-preview.md): provision AWS resources, configure secrets, deploy the API/worker and frontend, and validate the live path.
- [AWS preview template](infra/render-preview.yaml): DynamoDB, SQS, S3, Cognito and scoped runtime IAM.
- [Full infrastructure template](infra/template.yaml): supporting infrastructure for a more complete deployment.

The Render preview runs the API and actual SQS worker together, with one inference job at a time. Free compute can sleep or restart, and AWS usage may still be billable. Production requires configured AWS services, Cognito authentication and a suitable always-on worker.

## Current status and limitations

SkillVault is a hackathon build, not a certified hiring or production verification system.

- The repository-analysis worker is integrated with the real Bedrock/Strands path, not a generated mock score.
- Analysis samples up to five eligible source files from public repositories; it is not a comprehensive code audit or proof of individual authorship.
- The interview and practical assessment modules exist, but the canonical routes currently use placeholder questions and the evaluation handlers are not registered in the main worker.
- Portfolio export is a worker stub, and the public portfolio sharing UI is not complete.
- Static assessments do not execute candidate code. Model judgments and heuristic review flags require human interpretation.
- Live AWS provisioning, deployed flows and end-to-end browser behaviour should be verified separately.

## Documentation

- [API contracts](docs/contracts/API_CONTRACTS.md) and [OpenAPI JSON](docs/contracts/openapi.json)
- [Data schemas](docs/contracts/DATA_SCHEMAS.md)
- [Backend architecture](docs/contracts/MEMBER4_ARCHITECTURE.md)
- [AI integration and live verification](docs-ai-integration.md)
- [Interview and assessment integration](docs/verification-integration.md)
- [Frontend completion report](docs/frontend-completion-report.md)

## Team

| Member | Workstream |
| --- | --- |
| **Shreya S Gour** | AI & repository intelligence |
| **Navya** | Frontend & portfolio |
| **Ankita** | Interviews & skill verification |
| **Shreyas Joshi** | Backend & AWS infrastructure |

---

<div align="center">

**SkillVault · AWS Winter Hacks 2026**

Evidence over claims. Understanding over keywords.

</div>
