# AWS Winter Hacks 2026 — SkillVault

**Team:** kendrick.lmao | **Project:** SkillVault | **Category:** Evidence-based technical skills / learning and hiring support

**Repository:** https://github.com/skillvault-labs/skillvault  
**Review branch:** https://github.com/skillvault-labs/skillvault/tree/deploy/render-preview  
**Live frontend:** https://skillvault-web-hj0k.onrender.com

## What problem are we solving?

Portfolios and certificates often describe what someone claims to know, not what they can explain or apply. Generative AI makes polished output easier than ever, but neither AI assistance nor repository quality tells us how much a particular person understands.

## What did we build?

SkillVault uses real code as a starting point for evidence-backed competency reports. It pins source snapshots, orchestrates AI analysis with Strands and Amazon Bedrock, validates file/line evidence, and designs a candidate-owned assessment and portfolio experience. It retains uncertainty and supports human judgment rather than automated rejection.

## What makes it different?

Immutable source evidence rather than keyword-only matching; practical and repository-specific verification design; traceability, attribution uncertainty, consent-based sharing and deliberate security boundaries rather than guessing whether someone used AI.

## Demonstrable work

The frontend is reachable. The AI workstream previously ran actual AWS Bedrock inference and completed Strands analysis on a local pinned code snapshot. The AWS infrastructure and job API are implemented for integration; hosted services still require configured AWS resources. Full remote ingestion and hosted assessments are not claimed complete.

## Team

- Shreya S Gour — team lead; repository intelligence, AWS Bedrock and Strands.
- Navya — frontend and portfolio UX.
- Ankita — skill verification and assessment.
- Shreyas Joshi — backend, AWS infrastructure and security.

## Next steps

Complete cloud provisioning, remote ingestion verification, hosted authentication and durable worker validation; integrate verification sessions and portfolio publishing, test security/privacy boundaries, and conduct candidate and recruiter usability studies.

See [demo guide](DEMO_GUIDE.md), [testing](../TESTING.md), [architecture](../ARCHITECTURE.md) and [security](../SECURITY.md).
