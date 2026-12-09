# Fictional growth measurement examples

These files exercise the software. They contain no real employee answers, validated questionnaire or licensed Gallup item text. The custom examples are not Q12 scores.

Use **Growth → Measure definitions** to register the two items in `custom-definition.json`, or use the already seeded **Fictional recent development pulse** definition. A different authorized account must approve a new definition. The sample item keys, native ranges and units match the seeded definition.

Create a **new** dated wave in **Waves & imports** before importing a sample. Do not choose an already populated demonstration wave. Give a source name that explicitly identifies the data as fictional. CSV, XLSX and JSON examples contain the same four aggregate cells for two teams. Use the **aggregate** profile for these files.

| File | Intended use |
|---|---|
| `custom-definition.json` | Definition request payload or a reference for the item editor; custom family, explicit native scales and four-week recall window |
| `aggregate-native.csv` | CSV aggregate upload; means, eligible/responded/valid/unscored/missing counts |
| `aggregate-native.xlsx` | The same values in a formula-free workbook |
| `aggregate-native.json` | Paste the row array into the JSON measurement form |
| `temporary-respondent-scoring.csv` | Respondent-profile example with fictional temporary codes, two native item answers per respondent, one N/A and one missing response per item |

The respondent-profile example has 24 distinct fictional respondents, 22 valid answers per item, one unscored answer and one missing answer. Temporary codes support duplicate checks during scoring. The application retains only team-item/composite aggregates and provenance, not the individual codes or answers. Do not add names, email addresses or other identifying columns.

For aggregate data, `valid_n + unscored_n + missing_n = responded_n`, and respondents cannot exceed eligible staff. A cell below the configured minimum of at least 10 valid contributors is withheld. Missing or unscored answers do not become zero. An aggregate composite requires documented upstream respondent-level scoring evidence; averaging item means is not accepted as evidence that a composite was properly scored.

To test correction lineage, select the original published batch as **Superseded batch** and supply a complete corrected replacement for its cells. A different reviewer must approve it. The old batch and frozen evidence remain historical records. Evaluations using changed source cells must be recalculated before current decision use.
