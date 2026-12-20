# SkillVault frontend plan (Member 1 · Navya)

## What exists (20 Dec 2026)
- `feat/frontend-portfolio` was the init commit only. I merged `origin/main` and `origin/integration/release-candidate` into it, so the backend and Ankita's components are present. No teammate files were edited.
- **Backend contract:** `docs/contracts/openapi.json` (FastAPI, `/api/v1`). This is the source of truth for types.
  - Auth is a Cognito RS256 bearer token. `AUTH_MODE=dev` accepts HS256 tokens signed with `DEV_JWT_SECRET`, local only.
  - Error format is `{ error: { code, message, request_id } }`.
  - Lists are paginated as `{ items, next_cursor, count }`.
- **Ankita:** `frontend/components/verification/{InterviewWorkspace,PracticalAssessment,EvidencePanel,VerificationFeedback}.tsx` and `frontend/types/verification.ts`.
- There is no Next.js app, design system or API client yet.

## What I'll build (in `frontend/`)
1. **Foundation:** Next.js 15 App Router, TypeScript strict and Tailwind, with the Swiss editorial tokens and fonts. Also the shared components (`components/shared`), the AppShell, `gen:api` (openapi-typescript into `types/api.ts`) and a typed client in `lib/api`.
2. **Auth:** a server-side BFF.
   - Route handlers call the Cognito IdP API (SignUp, ConfirmSignUp, InitiateAuth, refresh, GlobalSignOut) and store tokens in **httpOnly cookies**.
   - The browser calls `/bff/api/v1/*`, which attaches the bearer token server-side. No tokens ever reach JS or web storage.
   - A dev-only sign-in mints an HS256 token for the backend's `AUTH_MODE=dev`. It is disabled in production and needs `SKILLVAULT_DEV_AUTH=true`.
   - Middleware guards the routes. Profile setup uses `PATCH /users/me`.
3. **Repository import:**
   - `POST /repositories/import`, then poll `GET /analysis/{job_id}`. Backoff runs 2 → 4 → 8 → 15s, pauses while the tab is hidden, and stops on a terminal state.
   - Retry goes through `POST /jobs/{id}/retry`.
   - The evidence explorer is built from `/repositories/{id}` and `/skills`.
4. **Dashboard:** built from `/portfolio`, `/repositories`, `/jobs`, `/assessments` and `/interviews`.
5. **Interview and assessment shells:** split-pane routes that mount Ankita's components, with callbacks wired to `/interviews*` and `/assessments*`.
6. **Public portfolio:** `/p/[username]` is SSR from `GET /portfolio/{username}`. The publish flow uses `POST`/`DELETE /portfolio/publish` with a consent dialog, and there are share links.
7. **Landing page.**
8. **Tests:** Vitest + RTL, Playwright + axe.
9. **P1:** Skill DNA (React Flow), Career, and the Admin shell.

Each chunk is lint-, typecheck- and build-checked, then committed.

## Local testing
The backend runs locally with `AUTH_MODE=dev` and a moto server standing in for DynamoDB/SQS/S3. Docker isn't available on this machine. AI analysis needs Bedrock credentials, so without them the analysis jobs are expected to fail. That exercises the failure and Retry states; success states are covered by tests with MSW fixtures.

## Open questions → `docs/frontend-integration-gaps.md`
- **Shreyas:**
  - Cognito pool and client IDs.
  - The app client needs `USER_PASSWORD_AUTH` enabled.
  - The `/portfolio/{username}` response schema is untyped (`{}`).
  - There's no per-item visibility API.
  - There's no GitHub OAuth connect.
- **Shreya:** there's no career/JD analysis endpoint.
- **Ankita:** the components expect synchronous feedback, but the backend evaluates asynchronously. The shell polls until a result exists.
