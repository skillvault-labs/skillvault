# SkillVault Frontend

Production-oriented React + TypeScript + Vite frontend for **SkillVault** (*Prove what you know. Not what you claim.*).

## Stack

- React 19 & TypeScript (strict mode)
- Vite 6 & Tailwind CSS v4
- React Router 7 & TanStack Query 5
- Lucide icons
- Vitest + React Testing Library & Playwright

## Design System

Swiss editorial palette:
- Background: `#F7F6F2`
- Primary text: `#171717`
- Accent: `#2447D5`
- Hairline borders: `#E4E2DC`
- Typography: Inter / Geist + JetBrains Mono

## Local Development

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

### Environment Variables

| Variable | Description |
|---|---|
| `VITE_API_BASE_URL` | Base URL of the canonical FastAPI backend (`backend.app:get_default_app`) |
| `VITE_COGNITO_REGION` | AWS Cognito region (e.g. `us-east-1`) |
| `VITE_COGNITO_USER_POOL_ID` | Cognito User Pool ID |
| `VITE_COGNITO_USER_POOL_CLIENT_ID` | Public Cognito App Client ID (no client secret) |
| `VITE_API_TIMEOUT_MS` | Optional request timeout in milliseconds (default `15000`) |

Never place AWS access keys, Bedrock tokens, or backend secrets in frontend environment variables.

## Scripts

```bash
npm run typecheck   # TypeScript strict check
npm run lint        # ESLint
npm run test        # Vitest + React Testing Library
npm run build       # Production build -> dist/
npm run test:e2e    # Playwright smoke tests
```

## Vercel Deployment

Set the Vercel project **Root Directory** to `frontend`. `vercel.json` is preconfigured with SPA rewrites and security headers.

Configure the `VITE_*` variables above in Vercel Project Settings → Environment Variables, and ensure the backend's `CORS_ALLOWED_ORIGINS` includes the exact deployed Vercel origin.

## Preserved Verification Components

Ankita's verification components are preserved and mounted directly on `/interviews` and `/assessments`:
- `components/verification/EvidencePanel.tsx`
- `components/verification/InterviewWorkspace.tsx`
- `components/verification/PracticalAssessment.tsx`
- `components/verification/VerificationFeedback.tsx`
- `types/verification.ts`

## Known Backend Integration Note

Per `docs/release-readiness.md`, `/api/v1/interviews` and `/api/v1/assessments` persist sessions and enqueue SQS evaluation jobs, while the private-session `VerificationJobHandlers` worker is not yet registered. The UI surfaces queued evaluation status transparently and never simulates verification results.
