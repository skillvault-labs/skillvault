# Security and responsible use

## Trust and access boundaries

- Use Cognito in staging/production, not local dev JWTs. The frontend BFF uses an HttpOnly session cookie and same-origin controls; verify actual Secure cookie behavior on HTTPS before production rollout.
- Authorize by authenticated owner and explicit role at the API; review job, snapshot, assessment, artifact and portfolio sharing permissions independently.
- Keep repositories, analysis data and assessment submissions private by default. Public sharing requires explicit consent and should expose only intended projections; revocation must be verified.
- Validate GitHub owner/repository identifiers and use bounded reads, timeouts, retries and rate limits. Never execute submitted repository code.
- Treat source and comments as untrusted input. Redact detected secrets, validate structured model responses, enforce file and line bounds, and reject invalid evidence. These controls mitigate but do not eliminate prompt injection, data disclosure or fabricated claims.
- Keep real credentials in server-side secret configuration. Never place AWS access keys, Bedrock bearer tokens, JWT secrets or GitHub tokens in Git, public logs, demo recordings or NEXT_PUBLIC variables. Rotate any accidentally exposed credentials.
- Use a dedicated least-privilege AWS runtime identity, scoped storage/queue access, HTTPS, exact origins and audit trails. The preview intentionally differs from the full production infrastructure.
- Apply explicit retention, deletion and access-review policies to candidate evidence; do not ingest private code without authorization.

## Responsible interpretation

SkillVault supports human review and candidate learning. Evidence and confidence are not proof of authorship, not a reliable AI-code detector, and not a sufficient basis for automated employment decisions. Provide candidates with context, an opportunity to explain and a human review path. Do not present an illustrative score or empty assessment as a verified result.

## Reporting vulnerabilities

Privately notify the repository maintainers through GitHub's private vulnerability reporting if enabled, or contact a maintainer privately. Include a minimal reproduction and affected revision; never post secrets or real candidate data in a public issue.

## Known limitations

Hosted authentication, queue execution, assessments and sharing require further live testing. No independent penetration test or security compliance certificate is claimed.
