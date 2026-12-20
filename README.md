# SkillVault

**Prove what you know. Not what you claim.**

SkillVault is an AI-powered technical credibility portfolio built for AWS Winter Hacks 2026. Instead of treating certificates, résumé claims or generated code as proof of mastery, it proposes competencies from real project evidence and supports a candidate's opportunity to defend that evidence through repository-specific questions and practical assessments.

[Open the live frontend](https://skillvault-web-hj0k.onrender.com) · [Architecture](ARCHITECTURE.md) · [Demo guide](docs/DEMO_GUIDE.md) · [Submission](docs/PROJECT_SUBMISSION.md)

![Actual deployed SkillVault landing page](docs/assets/live-homepage.jpg)

*Live frontend capture, 20 December 2026. The landing-page example is illustrative, not a real candidate record.*

## The workflow

1. Import a public GitHub repository and resolve its immutable commit.
2. Analyze the selected source with Amazon Bedrock Mantle and the Strands Agents SDK.
3. Validate proposed competencies against file paths and line ranges; keep uncertain attribution unknown.
4. Defend claims through repository-specific interviews and practical assessments (integration in progress).
5. Retain control over a portfolio and share selected evidence with consent (publishing integration in progress).

Repository evidence alone does not establish authorship, proficiency, or whether someone used AI. Scores are provisional evidence summaries, not hiring decisions.

## Technology

| Layer | Implementation |
|---|---|
| Frontend | Next.js, React, TypeScript, editorial typography and accessible evidence views |
| API | Python, FastAPI, Pydantic |
| Intelligence | Amazon Bedrock Mantle, Strands Agents, GitHub API |
| Infrastructure | AWS Cognito, DynamoDB, SQS, S3; CloudFormation templates |
| Hosting | Free Render web/API preview; API co-locates a bounded queue worker |
| Testing | pytest, Ruff, frontend type checking and build |

## Current verification status

| Area | Status as of 20 Dec 2026 |
|---|---|
| Frontend | Live on Render; landing page visually verified |
| Bedrock / Strands | Real AWS inference and two-agent analysis of a local pinned repository snapshot reported successful |
| AI test suite | 55 tests passed on the earlier AI repair branch, including opt-in live inference |
| Integrated candidate | Earlier release review: 116 passed, 1 skipped; not a rerun on this deployment commit |
| Remote GitHub ingestion | Commit-pinned implementation tested; live end-to-end attempts encountered network timeouts |
| Hosted API / worker | Deployment blocked pending actual AWS resources and securely configured credentials |
| Interview / assessment | Private verification components exist; canonical route/worker integration incomplete |
| Portfolio publishing | API scaffolding and UI work; hosted publishing not verified |

**Reviewer branch:** [deploy/render-preview](https://github.com/skillvault-labs/skillvault/tree/deploy/render-preview) integrates the workstreams. The default branch may lag the preview. The hosted preview is not a production-ready system.

## Run locally

From the reviewer branch, use the repository's environment templates and Docker Compose configuration. Never commit credentials.

```bash
git clone https://github.com/skillvault-labs/skillvault.git
cd skillvault
git switch deploy/render-preview
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest tests -q
```

For a configured local backend, initialize the services described in [deployment](DEPLOYMENT.md), then start:

```bash
uvicorn --factory backend.app:get_default_app --host 127.0.0.1 --port 8000
# In a separate configured terminal:
python -m backend.jobs.run_worker
# Frontend, in another terminal:
cd frontend
npm ci
npm run dev
```

Local auth is for local testing only. Do not expose dev JWT signing to the public internet. Use [AWS instructions](docs/AWS_INTEGRATION.md) for real inference and [testing](TESTING.md) for reproducible checks.

## Team — kendrick.lmao

| Member | Workstream |
|---|---|
| Shreya S Gour | Team lead, AI and repository intelligence |
| Navya | Frontend and portfolio experience |
| Ankita | Skill verification and assessment |
| Shreyas Joshi | Backend infrastructure and security |

## Documentation

- [Architecture](ARCHITECTURE.md)
- [Security and responsible use](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Deployment](DEPLOYMENT.md) · [Render preview setup](docs/render-preview.md)
- [Testing and limitations](TESTING.md)
- [AWS integration](docs/AWS_INTEGRATION.md) · [API reference](docs/API_REFERENCE.md)
- [Demo script and recording assets](docs/DEMO_GUIDE.md) · [Hackathon submission](docs/PROJECT_SUBMISSION.md)
- [Changelog](CHANGELOG.md)

Built by team kendrick.lmao for AWS Winter Hacks 2026.
