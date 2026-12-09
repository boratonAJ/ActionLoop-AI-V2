# Unified ActionLoop AI 2.1.0 API

`openapi.json` is regenerated from the merged FastAPI application. Interactive documentation is served at `/api/docs` and the live schema at `/api/openapi.json`.

All 96 path/method operations in the identified final baseline remain present. Nine operations are added: individual conversation-turn deletion; dataset onboarding list/upload/detail/validation/approval; verified insight list/creation; and deletion of an eligible, unreviewed intervention draft. The current schema contains 105 operations.

Requests remain authenticated and tenant/team scoped. New optional assistant context fields support dashboard anchors, onboarding state, conversation continuation and clarification choices. The new assistant intent union retains `accountability` alongside expanded analytical/onboarding intents. Report accountability remains a local calculation and cannot send or acknowledge a report.

The migration is additive, but some evidence requirements are deliberately stricter: tasks execute after launch, new intervention plans separate baseline/implementation/follow-up dates, and closure needs the latest evaluation and a disposition. Existing draft/review paths and old genuinely approved records are described in `../../START_HERE.md`. An unchanged endpoint path does not imply identical validation of previously ambiguous or invalid input.

Treat the machine-readable schema as the contract and the current merge report/verification record as evidence of exercised behavior. Provider and hosted-environment acceptance require separate execution.
