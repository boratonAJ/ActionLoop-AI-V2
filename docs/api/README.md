# API reference

The generated OpenAPI schema in `openapi.json` describes the exact methods, parameter limits, Pydantic schemas and error responses for this build. The running API serves the schema at `/api/openapi.json`; the versioned domain routes are `/api/v1/*`. Authentication is required except for login/session bootstrap and health. No route grants arbitrary SQL access. The operational response bodies include scope-specific data and must not be cached across users.

Use the application's client or a disposable fictional test account. Do not put bearer tokens or passwords in screenshots or source control. Refresh cookies are scoped to `/api/v1/auth`, with origin/header safeguards. Cross-tenant errors intentionally do not expose whether a guessed record exists.

The primary endpoint groups are authentication, bootstrap/dashboard, analytics, agent/history/evidence, knowledge, interventions/tasks/progress, evaluations/lessons, feedback/annotations/models, data/batches/exports, administration, audit, jobs and notifications. Endpoint presence does not supersede the verification boundaries in `../VALIDATION.md`.
