# Governed dataset onboarding

Use **Governance → Dataset onboarding** to prepare fictional or authorized organizational data for aggregate analysis. ActionLoop expects one supported layout and an explicit mapping. If an export mixes layouts, incompatible measures or unregistered teams, prepare a compatible export or register the missing reference data first.

## Onboarding and review

1. Register reporting quarters, an active survey instrument and the organizational hierarchy before uploading. A demonstration workspace accepts fictional data only. Use codes for respondent identifiers and omit names, contact details and other sensitive columns from the source file.
2. Stage a UTF-8 CSV or a single-sheet Excel workbook (.xlsx). Files can contain up to 5 MB, 100 unique columns and 20,000 records. Replace spreadsheet formulas with values before uploading. ActionLoop records the filename, SHA-256 fingerprint, upload date, uploader and column structure. Staging leaves dashboard and assistant data untouched.
3. Review the suggested layout and each column mapping. Choose a source column or **Not provided** for every field. Confirm the respondent identifier type, date format, score scale and survey instrument. Match custom team and dimension labels to registered values when necessary. Suggestions come from a fixed local header dictionary.
4. Choose **Validate and preview**. Review the mapping, quality issues, eligible team-quarter samples and the **Questions this dataset can answer** report. A reopened batch requires the original byte-for-byte file to repeat validation. Stage a corrected file as a new batch.
5. A different authorized reviewer checks the aggregates, scope and available analyses. They enter a rationale and choose **Approve and publish**. A collision or changed validation revision blocks the whole import. Publication records the mapping, quality report, publication time, reviewer and rationale. Choose the published quarter and team in the dashboard to see the released values.

Analysts upload and confirm their own batches. Approvers need access to all teams covered by the mapping and validation. Upload, validation and publication each produce an audit event.

## Canonical fields

| Fields | Required and supported values |
| --- | --- |
| Organization, business unit, department, team | Team is required. Resolve it by registered ID, unique name or confirmed alias. The registered hierarchy supplies the organization, unit and department when their columns are absent. If supplied, each must match the registered value. |
| Reporting period | Required. Use a registered quarter such as 2026-Q4, or a valid ISO date such as 2026-10-01 converted to its calendar quarter. |
| Survey instrument | Required. Choose an active registered instrument for the file, or map its ID or unique name. |
| Eligible headcount | Required. A whole number from 1 to 100,000. Rows for the same team-quarter must agree. Use average quarter headcount for turnover compatibility and a consistent eligible denominator for participation. |
| Survey responses | Required for aggregate rows. A whole number from zero to eligible headcount. Respondent layouts derive the count from distinct respondent codes. |
| Respondent identifier | Required for respondent layouts. Confirm anonymous or pseudonymous employee code. Use up to 100 characters with letters, digits, underscores, periods, colons and hyphens. A code can belong to only one team in a quarter. |
| Survey question, engagement dimension and survey score | Required together in the long layout. A question maps to one dimension per instrument. Confirm 0–100 or 1–5 scores. The latter maps linearly to 0–100. |
| Canonical dimension scores | Recognition, Manager Support, Role Clarity, Workload and Well-being, Growth and Development, Psychological Safety, Communication, Team Collaboration, Organizational Trust, and Resources and Enablement. Map one column per supplied dimension for aggregate or wide layouts. The engagement index requires eight releasable dimensions. |
| Voluntary departures | Optional team-aggregate integer from zero to headcount. |
| Absence days and scheduled workdays | Optional paired team-aggregate counts. Scheduled workdays must be positive, with absences between zero and that total. |
| Productivity index, operational quality, customer satisfaction, safety incidents | Optional team-aggregate measures. Use a comparable standardized productivity index, quality and satisfaction scores from 0 to 100, and whole-number safety counts. Provide finite, nonnegative values. |
| Outcome measure and attendance measure labels | Optional descriptors for mapping review. Outcome analysis uses dedicated numeric columns and their required denominators. |
| Feedback comment | Optional to identify for exclusion. Comments are discarded during file processing. |
| Intervention reference | Optional registered intervention ID belonging to the same organization and team. It is checked as a foreign key. Create interventions and evaluations through their own workflows. |

### Supported layouts

- **Team aggregate** uses one record per team-quarter with headcount, responses and optional dimension and operational values. Verify dimension contributor counts before attesting to aggregate scores.
- **Respondent wide** uses one row per coded respondent and team-quarter with separate columns for dimension scores.
- **Respondent long** uses one row per coded respondent, team-quarter and question. It averages available items within each respondent and dimension before calculating the team average. Each respondent contributes equally to that dimension.

To import survey and operational values for the same group, prepare one merged team-aggregate file. A published team-quarter cannot accept a second upload.

## Validation and privacy

Validation checks the confirmed mapping, calendar dates and quarter registration, numeric types and ranges, duplicate keys, missing required values, registered intervention references and the organization hierarchy. Row-level errors block the batch. Publication adds new observation keys and preserves existing records.

By default, fewer than 10 eligible staff or survey responses suppresses a team-quarter. Respondent layouts also suppress dimension scores with fewer than 10 contributors. Installations can raise this threshold. Suppression precedes preview and publication. Optional blanks stay unavailable in analytics and are excluded from values and denominators. A recorded zero remains a valid measurement.

The initial preview shows record shape and populated-field counts. Validated samples show team aggregates and coverage. The workflow stores mapping metadata, quality results, authorized aggregate samples and eligible aggregates awaiting approval. Respondent codes are hashed with a temporary per-validation key for deduplication. Files, row-level scores, identifiers and comments are discarded after processing. The validation flags common identifying columns and rejects contact identifiers in respondent codes. Format checks cannot prove de-identification. Use approved pseudonyms and organizational authorization.

Schema detection and validation use deterministic local rules without external AI calls. The workflow provides no individual employee analytics.

## Supported analyses

The coverage report describes this batch. Published results in the dashboard and assistant also respect the selected scope, quarter, filters and analytical checks. Unsupported questions list the inputs needed.

- Participation needs headcount and response counts. The engagement index needs eight eligible dimensions. Team comparisons need comparable instruments and eligible teams in the same quarter. The default trend comparison needs a preceding registered quarter with compatible data, and analysts can explicitly select another comparison period.
- Dimension comparisons need eligible scores. They describe survey signals alongside coverage.
- Attendance, turnover, productivity, quality, satisfaction and safety require their specific numeric fields. Attendance uses both day counts. Turnover uses departure counts and headcount.
- Associations need a varying dimension and outcome in at least 12 matched team-quarter observations across three teams using one instrument. Scope, lag and model type can impose further restrictions. Associations are observational.
- Feedback themes need reviewed aggregate theme counts and denominators. Intervention evaluation needs independent approval, execution records, eligible baseline and follow-up windows, a success metric and a defensible comparison.


## Try the flow in the local prototype

1. Sign in to the Meridian Works workspace. Open **Governance → Dataset onboarding**, then select **Download sample CSV**. The file contains three fictional teams from Customer Operations East. [Sample CSV](../apps/web/public/actionloop-sample.csv)
2. Upload the file. It uses the **Core Engagement Survey** and reporting quarter **2034-Q3**. If a fresh installation has no such quarter, an administrator can register it under **Governance → Data quality & ingestion → Reporting period registry**.
3. Review the mappings and confirm the dataset and aggregate coverage. Click **Validate and preview**. View the mapped measures and open **Questions this dataset can answer**.
4. Select **Ask about this step** and type a question such as “Could I compare engagement across teams with this file?” or “What’s missing for an engagement trend?” The assistant uses the open batch’s validation report and checks the caller’s access.
5. To publish, sign out and sign in with a separate approver account. Open the staged dataset, enter a rationale, and click **Approve and publish**. In **Dashboard**, select **2034-Q3** and **Customer Operations East · A**. The example records 8 absence days over 200 scheduled workdays for **4% absenteeism**.

The local API handles onboarding help, question interpretation, permissions, calculations and evidence. The optional external model explains eligible analytical evidence when enabled. Uploads, field mapping, validation reports and onboarding guidance are processed locally.
