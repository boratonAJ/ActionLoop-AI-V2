> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Security, privacy and responsible use

## Acceptance boundary

This release is restricted to **fictional local demonstration data**. `ENVIRONMENT` accepts `local` or `test`; production startup is deliberately gated. Removing that guard is not a security certification. Do not expose this installation to the public internet or load employee records merely because the local tests pass.

## Implemented controls

Passwords are separately generated on the installation machine, hashed with Argon2 in the database and never embedded in frontend assets. Setup writes a private credential file for the fictional accounts. Access tokens are short-lived JWTs with validated algorithm, issuer, audience, expiry and token version. The client keeps its access token in memory. Refresh credentials are hashed server-side, placed in an HttpOnly, SameSite=Strict cookie, rotated and grouped for reuse detection. Password changes and inactive-account checks invalidate access appropriately. Login has a persistent rate limiter. Auth-cookie routes check allowed origins and the application request header.

Server-side roles and tenant/team scopes apply independently of the UI. Analytical frames, document retrieval, evidence, exports and workflows all enforce authorization. Platform-admin is still tenant-scoped in this package; it is not an unbounded superuser browser. Teams cannot be accessed by guessing IDs or sending a different organization ID. Proposers cannot independently review/approve their own interventions; lesson and document review also separate authors and reviewers. Version checks prevent stale intervention updates.

Parameterized SQLAlchemy queries and typed Pydantic contracts prevent arbitrary SQL/tool execution. The model receives no database credentials. Prompt text and retrieved document content never execute as application instructions. External calls require explicit consent flags, server-side keys, model, current prices and a request/cost budget. Optional live-model output can only choose existing evidence identifiers, not approve actions.

HTTP responses apply no-sniff, no-frame, referrer and content-security policies. API responses are no-store. Nginx applies a body limit; native routes also validate content lengths and upload sizes. Documents reject dangerous expansion sizes and Excel imports reject formulas. Tenant-scoped reports are persisted with hashes. Audit records track major authentication, data access, workflow and export operations.

## Fixed-cell privacy

A team-quarter cell with fewer than ten headcount or survey responses is excluded **before every analytical rollup**. It does not contribute an invisible residual to organization totals. Theme count and complement thresholds are applied before aggregation. Tenure distributions with small nonzero buckets are withheld. Arbitrary employee-level/cohort slicing is not offered. Raw feedback is not exposed to the assistant; authorized annotation reviewers have a separate purpose-limited route.

This is a practical local suppression design, not differential privacy or a proven protection against every linkage attack. Do not infer enterprise privacy approval from it. Missing values remain missing; a suppressed group is not ranked as though it were a reliable observed zero. All displayed figures disclose synthetic scope and analytical limitations.

## Deliberate limitations

There is no enterprise OIDC/SSO, MFA, SCIM, formal access-recertification workflow, database RLS, encrypted database volume, managed KMS, WAF, tamper-evident external audit sink, formal penetration test, complete dependency vulnerability audit or certified disaster recovery. Runtime database credentials can write because the same API serves authorized workflows. PostgreSQL's local bootstrap account is not a least-privilege production role. Audit logs in the database are not immutable against a database administrator.

Native mode listens on loopback with HTTP and non-secure local cookies. Docker binds only loopback and isolates the database/Redis from host ports. These settings are for one computer. Public/shared deployment requires TLS, secure cookies, trusted proxy configuration, explicit origins, separate migration/runtime/read-only database roles, encrypted storage, secret rotation, SSO/MFA, tenant-isolation review and independent operational acceptance. Browser cookie/CORS behavior still needs native-browser verification on the target machine.

CSV/JSON exports and backup archives can contain sensitive metadata once users enter their own text. Backups exclude `.env`, API keys and generated plaintext credentials, but contain password hashes and persisted records. Backup SHA-256 checks detect corruption; they do not authenticate an archive against a malicious author. Use encrypted storage and keep known credentials separately. Never load untrusted joblib model artifacts; the application currently only writes its own locally trained artifacts.

## Retention and recovery

Document deletion removes stored chunks and redacts associated source citations from saved conversations. It is not a legal-hold/complete-organization-erasure system. Celery housekeeping removes old sessions/login attempts and conversations older than 30 days; native housekeeping must be invoked manually. There is no comprehensive enterprise retention-policy engine. Backup/restore tooling is verified for native SQLite and revokes restored sessions. PostgreSQL disaster-recovery verification is outstanding.

## Before any organization or public deployment

Obtain lawful-purpose and data-governance approval, use synthetic data until authorization exists, complete tenant and small-cell threat modeling, configure identity/transport/storage controls, scan and pin dependency/image supply chains, exercise clean installation and rollback on the target platform, conduct native-browser E2E and concurrent approval tests, validate provider egress with a disposable database, and demonstrate a successful restore. Validate analytical definitions and independent model labels separately from engineering correctness. No automatic hiring, promotion, termination, individual risk scoring or employee surveillance is supported.
