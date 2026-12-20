# Frontend integration gaps

The frontend codes against `docs/contracts/openapi.json`. None of the gaps below were worked around with a fake backend.

## Shreyas (backend / auth)
1. **No Cognito pool or client IDs.**
   - The frontend needs `NEXT_PUBLIC_COGNITO_USER_POOL_ID` and `NEXT_PUBLIC_COGNITO_CLIENT_ID`. Both are public identifiers, not secrets.
   - Without them, sign-in only works locally through the dev path (`SKILLVAULT_DEV_AUTH=true`, which mints HS256 tokens for backend `AUTH_MODE=dev`). That path is hard-disabled when `NODE_ENV=production`.
2. **The app client needs `USER_PASSWORD_AUTH` and `REFRESH_TOKEN_AUTH` enabled, and no client secret.**
   - The Next.js server (`/bff/auth/*`) calls Cognito `InitiateAuth`, `SignUp`, `ConfirmSignUp`, `ResendConfirmationCode` and `GlobalSignOut`, and stores tokens in httpOnly cookies.
   - MFA and other challenges are not supported yet. The user sees a clear message instead.
3. **`GET /api/v1/portfolio/{username}` has an untyped 200 response (`schema: {}`).** The frontend assumes `PublicPortfolioView`. Please set `response_model`.
4. **There is no endpoint that reports the owner's publish status.** Nothing returns the current username, scope or consented_at after `POST /portfolio/publish`, so the settings UI can't show "published as X" after a reload.
5. **There is no per-item visibility API.** Only `ShareScope` exists (summary / verified_skills / full_public), so the brief's per-competency visibility can't be built.
6. **There is no GitHub OAuth connect.** The profile stores `github_username` only, and the UI says so.
7. **Interview turns have no evidence line ranges.**
   - `InterviewTurn.referenced_files` is paths only, and there is no `difficulty`.
   - The adapter passes paths with lines `0–0` instead of inventing line numbers, and sets `difficulty: 'intermediate'`.
8. **The OpenAPI spec marks defaulted fields as required.** For example, `AssessmentCreateRequest.difficulty` comes out required in the generated TypeScript. The frontend sends it explicitly.

## Shreya (AI)
9. **There is no career / job-description analysis endpoint.** The Career page has not been built.

## Ankita (verification)
10. **Sync props vs async evaluation.**
    - `InterviewWorkspace.onSubmit` and `PracticalAssessment.onSubmit` expect the result synchronously, but the backend enqueues `INTERVIEW_EVALUATION` / `ASSESSMENT_EVALUATION`.
    - `frontend/lib/verification/adapters.ts` submits, then polls `GET /interviews/{id}` or `GET /assessments/{id}` at 2 → 4 → 8 → 15s, giving up after 3 min.
    - On timeout it throws, so your component shows its retry error. Retrying would re-submit, and the backend may then return 409.
    - Suggestion: add a "pending evaluation" state or an `onPending` callback to the components.
11. **Your components hard-code `#737373` (4.38:1 on `#F7F6F2`, below AA) and `#595959`.**
    - The design tokens use `--muted: #6B6B6B` (4.93:1).
    - Please switch to the Tailwind classes `text-muted`, `border-rule` and `text-accent`.
    - `EvidencePanel` also always renders `:start–end`, even when lines are unknown (0).

## Local environment notes
- Use `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000` locally. With Node 18, `localhost` resolved to IPv6 and the proxy returned `API_UNREACHABLE` against a uvicorn bound to 127.0.0.1.
