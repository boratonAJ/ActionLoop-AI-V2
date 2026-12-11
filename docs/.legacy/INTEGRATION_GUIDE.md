> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Integrating with the existing application without duplication

This package cannot be applied as an automatic patch to an unavailable repository. Do not overwrite the existing application or run this baseline migration against its database. Preserve a branch, complete backup and verified restore first.

## Inventory before merging

Record the existing frontend framework/routes, API contracts, authentication/SSO, tenant/team definitions, migrations, KPI definitions, survey instruments, intervention states, retrieval ACLs, model/evidence artifacts, tests, source data manifests, deployment settings and known acceptance gaps. Match them by behavior and data ownership, not by similarly named screens.

| Existing capability | Canonical component in this package | Integration decision |
|---|---|---|
| Authentication/authorization | `security.py` + backend dependencies | Keep the proven existing identity provider; adapt scoped principals rather than adding a second login authority |
| KPI calculations | `registry.py` + `analytics.py` | Reconcile denominators/scales/source lineage; retain one authoritative implementation |
| Existing Ask Agent | `agent.py` + persistent sidebar/context store | Upgrade its response contract and dashboard integration; do not add another standalone assistant route |
| Document registry/retrieval | `rag.py` + knowledge endpoints | Preserve document IDs, version lineage, ACLs, citations and embedding dimensions; reindex only with a documented migration |
| Intervention workflow | `workflows.py` + execution UI | Map existing states/approvals to one state machine; do not duplicate decision records |
| Evaluation/learning | `evaluation.py` + governed lessons | Retain approved plans, outcomes and reviewer evidence; never reinterpret fixture reviews as real approvals |
| Existing synthetic datasets | import/validation services | Inventory every source file, map columns, reconcile rows and retain explicit reject reasons |
| Deployment/jobs | Compose + `jobs.py` | Reuse established infrastructure; replace local adapters only where needed |

## Data migration discipline

Create staging mappings for organizational IDs, quarter definitions, survey instruments, metric units and existing observation keys. Record whether each source row is accepted, rejected or needs mapping. Preserve original identifiers in a lineage map. Do not overwrite existing team-quarter observations to force a merge. Version incompatible survey instruments and suppress invalid comparisons. The aggregate import contract is intentionally strict; legacy files need explicit transformation, not ad-hoc column dropping.

Migrate annotations and gold labels only with their actual reviewer identities, submission states, adjudication history and approved purpose. Generated comments are not independent human labels. Retain existing model artifacts and evaluation provenance separately from the new fixture. Never reset a validated registry just to make a demo visually consistent.

## Regression and acceptance

Run the old tests before integrating and preserve their results. Add contract tests connecting the existing API to the sidebar's typed visualization plans. Test stale contexts, missing data, cross-tenant/team access, document ACLs, source citations, approval segregation, concurrent/stale decisions, evaluated outcomes and rollback. Reconcile original source-file totals separately from this package's 30,505 new fixture rows.

Adopt a component only after its real user journey works against the existing persistence and authorization boundaries. A source-file presence or endpoint response is not proof of functional equivalence. Keep unverified organizational capabilities gated. Produce a migration report with before/after counts, rejected rows, preserved identifiers, test evidence and a tested rollback. That report does not exist in this package because the original system was not provided.
