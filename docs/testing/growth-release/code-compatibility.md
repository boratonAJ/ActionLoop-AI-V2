# Growth release code and API compatibility audit

Actual application versions compared: **2.1.0 → 2.2.0**.

The current OpenAPI document was generated directly from the application. Both applications were imported in separate isolated processes; no external service or application background worker was started.

## Interface preservation

- HTTP operations: **105 original, 130 current, 0 removed, 25 added**.
- Original published OpenAPI operations missing from the current application: **0**.
- Public AST declarations: **485 original, 612 current, 0 removed**.
- Changed existing callable signatures: **2**; detected incompatible Python call shapes: **0**.
- Original backend/script test files: **21**; retained: **21**; byte-identical: **21**; removed test names: **0**.

### Existing callable signature changes

| Declaration | Compatibility assessment |
|---|---|
| `services/api/app/agent.py:proposal_for` | Existing positional/keyword call shape remains accepted; see exact old/new signature in JSON. |
| `services/api/app/evaluation.py:evaluation_schedule` | Existing positional/keyword call shape remains accepted; see exact old/new signature in JSON. |

## Reviewed request-schema changes

Four original operations have expanded request schemas: `POST /agent/ask`, `POST /interventions`, `PUT /interventions/{iid}` and `POST /lessons` (all under `/api/v1`). They add optional growth context, growth measure/wave/target references, or lesson categories. The two new outcome enum values preserve all five original values; the comparison-team limit increases from 30 to 100. Quarterly plan requirements are now enforced conditionally by the runtime validator to support dated waves. Existing five-outcome plans retain their quarterly validation and previous serialized shape. No new field is required for an old valid request. Runtime review-policy changes remain separate from this input-shape assessment.

## Additive storage and migration

SQLAlchemy metadata contains **6 additional tables**, with **0 original tables removed**.

- `growth_definitions`
- `growth_delivery_records`
- `growth_imports`
- `growth_protocols`
- `growth_readings`
- `growth_waves`

The existing `lessons` table adds `category`, `source_status` and `next_action`. The six new tables keep measurement definitions, waves, imports, readings, protocols and delivery evidence separate from the operational observation table.

`0006_growth_measurement` follows `0005_unified_release`. Original migration files remain unchanged. The new migration uses table-existence checks for fresh metadata precreation and additive lesson-column defaults. Executed SQLite preservation/idempotence evidence is covered by the migration tests; this structural comparison is not a PostgreSQL execution claim.

## Intentional runtime behavior changes

The original experiment endpoints remain available. Real growth-labelled raw panels are rejected in favor of approved registered-source protocols. Generic real raw-panel arithmetic remains available with unverified-source labels, but it cannot receive a new impact review. The review restriction also covers historical pending real raw panels; historical already-reviewed records remain readable. Synthetic demonstrations remain supported.

Direct growth outcomes, item/wave references and targets extend the evaluation contract. Legacy evaluation serialization retains its five-outcome request shape. Reviewed measurement/implementation lessons may document inconclusive evidence without asserting an effect. New report snapshots preserve exact native growth values; historical v1 snapshot hashes retain their original path.

## Shipped example validation

Validation used the shipped custom definition, independent definition approval, the actual CSV/XLSX parser and Pydantic import schema, independent publication, and persisted released readings in a temporary synthetic SQLite database. No example files were edited.

| File | Result | Input rows | Published cells |
|---|---:|---:|---:|
| `custom-definition.json` | passed | — | — |
| `aggregate-native.csv` | passed | 4 | 4 |
| `aggregate-native.xlsx` | passed | 4 | 4 |
| `aggregate-native.json` | passed | 4 | 4 |
| `temporary-respondent-scoring.csv` | passed | 48 | 2 |

Aggregate CSV/XLSX/JSON cells are equivalent: **True**.

The JSON audit records source SHA256 values, exact native means, valid/responded/eligible/unscored/missing counts, detected interface changes and every original test-file comparison. Public Python checks cover declared names and signatures, not every imported alias or arbitrary semantic behavior. Full regression, migration, browser and transport verification remain separate evidence.
