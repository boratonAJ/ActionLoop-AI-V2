# Source-system integration contract

## Fictional source replay

The bundled source service exposes `/health`, `/v1/events`, `/v1/hris`, `/v1/surveys` and `/v1/operations`. Authentication protects the data endpoints with `SOURCE_SIMULATOR_TOKEN`; the health endpoint contains no data. The baseline is the shipped aggregate CSVs. Each new cursor deterministically changes the latest available quarter's workload/dimension and operational values, exercising correction/reconciliation behavior. It does not simulate an unlimited future time series or claim a vendor integration.

The app creates a connector, pulls an immutable staging page, validates it using the same aggregate contract as file imports and explicitly publishes it. A pull alone cannot change the dashboard or checkpoint. An idempotency key returns the same staged run. Publication checks the baseline snapshot and source cursor, rejects stale conflicting changes and persists prior observations/dimensions/themes before replacement. Outdated qualitative aggregates are invalidated instead of silently attached to corrected metrics. Historical source files are unchanged.

## Registered HTTPS source

The browser selects an operator-installed source key; it cannot supply an arbitrary URL or credential. Put this JSON in `.local/source-systems.json` on the host:

```json
{
  "approved_contact_center": {
    "url": "https://approved-source.example/api/actionloop-events",
    "token_env": "CONTACT_CENTER_SOURCE_TOKEN",
    "data_classification": "real"
  }
}
```

For native mode set `SOURCE_SYSTEMS_JSON_FILE` to the absolute path and set the token variable in the server environment or private `.env`. Docker mounts the registry under `/run/secrets/source_systems`; set token values in private `.env.connectors` and recreate services. Do not put actual tokens in the registry or browser. The registry is an administrator trust boundary; restrict endpoints and outbound networking at the host. Redirects are not followed.

The source receives `organization_id` and opaque `cursor` query parameters and returns:

```json
{
  "schema_version": "1.0",
  "data_classification": "real",
  "events": [
    {
      "event_id": "stable-source-event-123",
      "source_revision": 1,
      "row": {"team_id": "registered-team-id", "period": "2026-Q3"}
    }
  ],
  "next_cursor": "next-source-checkpoint"
}
```

The abbreviated row above is explanatory, not a valid import. Supply **every** field in `app.ingestion.REQUIRED`, including instrument ID, headcount/responses, outcome numerators/denominators and all declared dimension columns. Refer to the existing import template/API, not arbitrary vendor field names. Pages are bounded to 5 MB and 20,000 events; pagination rather than removing resource safeguards is the production approach. Empty pages are permitted when the contract and checkpoint semantics are valid.

The response classifier must match its registered source and the tenant classifier. A real source cannot publish into a synthetic tenant. Record classification is an operator/source assertion, not an algorithm that proves arbitrary uploaded numbers are fictional. Do not relabel real data to bypass the egress gate.

## New real-data tenant

Use a separate installation with `DATA_MODE=real` and `SEED_SYNTHETIC=false`. Create the empty schema through the explicit initializer. Define authorized organizational mappings:

```json
{
  "units": [{"id":"client_unit_1","name":"Customer Experience"}],
  "departments": [{"id":"client_dept_1","name":"Contact Center","unit_id":"client_unit_1"}],
  "teams": [{"id":"client_team_1","name":"Operations East","department_id":"client_dept_1","work_arrangement":"hybrid"}]
}
```

Using server-side migration credentials and the application's interpreter:

```bash
python scripts/provision_tenant.py --org-id client_org --name "Approved Client" --admin-email admin@client.example --hierarchy hierarchy.private.json --credentials-output credentials.private.json --confirm-real-tenant
```

This creates an empty tenant, initial survey instrument, reporting periods, hierarchy and one private administrator credential. It does not fabricate source observations, model approval or financial validation. The primary dashboard remains quarter based; finer cadence source data must be explicitly aggregated to defined comparable quarters. Multiple independent administrative/reviewer accounts and enterprise access provisioning require the existing administration workflow.

## Acceptance per external source

Obtain source-owner authorization, confirm entity/period/instrument mappings, reconcile numerators and denominators, test initial/backfill and incremental extraction, duplicate events, correction conflicts, schema drift, missing/invalid rows, partial failures, checkpoint replay, revoked credentials, tenant isolation and deletion/retention obligations. Record permitted payload classification and approved destinations. One working canonical adapter does not certify every vendor's API.
