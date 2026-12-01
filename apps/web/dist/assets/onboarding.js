import { api, post, useQuery } from './api.js';
import { focusAssistant, refresh, setState } from './store.js';
const base = '/data/onboarding';
const datasetFileTypes = '.csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const profiles = {
    aggregate: 'One row per team and quarter',
    respondent_wide: 'One row per respondent with scores in separate columns',
    respondent_long: 'One row per respondent and survey question',
};
const statusLabels = {
    uploaded: 'Mapping required', needs_changes: 'Changes required', validated: 'Ready for independent review', published: 'Published',
};
const measureUnits = {
    absence_days: ' days', scheduled_days: ' days', quality: '%', leavers: ' departures',
    productivity: ' index points', safety_incidents: ' incidents',
};
const timestamp = (value) => new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
const dimensionKey = (label) => label.toLowerCase().replace(/[^a-z0-9]+/g, '_');
export function DatasetOnboarding({ b, canUpload, canReview }) {
    const batches = useQuery(base);
    const [selected, setSelected] = React.useState('');
    const [batch, setBatch] = React.useState(null);
    const [file, setFile] = React.useState(null);
    const [busy, setBusy] = React.useState(false);
    const [message, setMessage] = React.useState('');
    const [error, setError] = React.useState('');
    const account = React.useRef(b.user.id);
    React.useEffect(() => { account.current = b.user.id; return () => { account.current = ''; }; }, [b.user.id]);
    React.useEffect(() => {
        setState({ onboardingContext: { dataset_id: batch?.id ?? null, version: batch?.version ?? null } });
        return () => setState({ onboardingContext: null });
    }, [b.user.id, batch?.id, batch?.version]);
    async function run(work) {
        setBusy(true);
        setError('');
        setMessage('');
        try {
            await work();
        }
        catch (err) {
            if (account.current)
                setError(err instanceof Error ? err.message : 'Unable to complete this step.');
        }
        finally {
            if (account.current)
                setBusy(false);
        }
    }
    function accept(next, dataset) {
        if (!account.current)
            return;
        setSelected(next.id);
        setBatch(next);
        setFile(dataset);
    }
    function stage(dataset) {
        void run(async () => {
            const body = new FormData();
            body.append('file', dataset);
            accept(await api(base, { method: 'POST', body }), dataset);
            batches.reload();
        });
    }
    return React.createElement("section", { className: "panel onboarding" },
        React.createElement("div", { className: "panel-heading onboarding-heading" },
            React.createElement("div", null,
                React.createElement("h2", null, "Dataset onboarding"),
                React.createElement("p", { className: "muted" }, "Confirm the column mapping and review validation before publishing team-level results.")),
            React.createElement("button", { className: "button secondary", type: "button", onClick: focusAssistant }, "Ask about this step")),
        b.organization.synthetic && React.createElement("p", { className: "inline-note amber" }, "Use fictional data in this workspace."),
        React.createElement("div", { className: "form-grid onboarding-controls" },
            canUpload && React.createElement("div", { className: "onboarding-upload" },
                React.createElement("label", null,
                    "Stage a dataset",
                    React.createElement("input", { type: "file", accept: datasetFileTypes, disabled: busy, onChange: (event) => {
                            const dataset = event.target.files?.[0];
                            if (dataset) {
                                stage(dataset);
                                event.target.value = '';
                            }
                        } }),
                    React.createElement("small", null, "UTF-8 CSV or single-sheet Excel (.xlsx) \u00B7 up to 5 MB and 20,000 records")),
                b.organization.id === 'org_demo' && b.organization.synthetic && React.createElement("a", { className: "link", href: "/assets/actionloop-sample.csv", download: true }, "Download sample CSV")),
            React.createElement("label", null,
                "Open a staged dataset",
                React.createElement("select", { value: selected, disabled: busy, onChange: (event) => {
                        const id = event.target.value;
                        if (!id) {
                            setSelected('');
                            setBatch(null);
                            setFile(null);
                            return;
                        }
                        void run(async () => accept(await api(base + '/' + id), null));
                    } },
                    React.createElement("option", { value: "" }, batches.loading ? 'Loading datasets…' : 'Select a dataset'),
                    batch && !batches.data?.some(item => item.id === batch.id) && React.createElement("option", { value: batch.id }, batch.filename),
                    batches.data?.map(item => React.createElement("option", { key: item.id, value: item.id },
                        item.filename,
                        " \u00B7 ",
                        statusLabels[item.status],
                        " \u00B7 ",
                        timestamp(item.created_at)))))),
        (error || batches.error) && React.createElement("p", { className: "error-box", role: "alert" }, error || batches.error),
        busy && React.createElement("p", { role: "status" }, "Working\u2026"),
        message && React.createElement("p", { className: "inline-note", role: "status" }, message),
        batch && React.createElement(BatchReview, { key: batch.id + ':' + batch.version, batch: batch, b: b, canUpload: canUpload, canReview: canReview, file: file, setFile: setFile, busy: busy, validate: choice => {
                if (!file)
                    return;
                void run(async () => {
                    const body = new FormData();
                    body.append('file', file);
                    body.append('mapping', JSON.stringify({ ...choice, confirmed: true, version: batch.version }));
                    accept(await api(base + '/' + batch.id + '/validate', { method: 'POST', body }), file);
                    batches.reload();
                });
            }, approve: note => void run(async () => {
                accept(await post(base + '/' + batch.id + '/approve', { note, version: batch.version }), null);
                batches.reload();
                refresh();
                setMessage('Approved aggregates are available in the published reporting quarters.');
            }) }));
}
function BatchReview({ batch, b, canUpload, canReview, file, setFile, busy, validate, approve }) {
    const source = batch.source, report = batch.report, saved = batch.mapping;
    const instrument = b.instruments?.find((item) => item.id === saved?.instrument_id);
    const canEdit = canUpload && batch.actor_id === b.user.id && batch.status !== 'published';
    const [choice, setChoice] = React.useState(batch.mapping ?? {
        profile: source.suggested_profile, columns: source.suggestions, instrument_id: '', identifier_type: 'none',
        period_format: 'quarter', score_scale: '0–100', team_aliases: {}, dimension_aliases: {}, synthetic_confirmed: false,
    });
    const [confirmed, setConfirmed] = React.useState(false);
    const [note, setNote] = React.useState('');
    const change = (next) => { setChoice(old => ({ ...old, ...next })); setConfirmed(false); };
    return React.createElement("div", { className: "onboarding-review" },
        React.createElement("div", { className: "panel-heading" },
            React.createElement("div", null,
                React.createElement("h3", null, batch.filename),
                React.createElement("p", { className: "muted" },
                    source.row_count.toLocaleString(),
                    " source records \u00B7 Staged ",
                    timestamp(batch.created_at),
                    " by ",
                    batch.uploader)),
            React.createElement("span", { className: "badge" }, statusLabels[batch.status])),
        canEdit && React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); if (confirmed && file)
                validate(choice); } },
            React.createElement("fieldset", { disabled: busy },
                React.createElement("legend", null, "Confirm the column mapping"),
                React.createElement("p", null,
                    "Review each suggested field. Choose ",
                    React.createElement("strong", null, "Not provided"),
                    " when your file lacks that field. Teams resolve to the hierarchy registered in ",
                    b.organization.name,
                    ". Feedback and measure labels help document the export. Released outcomes need the corresponding numeric fields."),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "File layout",
                        React.createElement("select", { value: choice.profile, onChange: (event) => change({ profile: event.target.value }) }, Object.entries(profiles).map(([key, label]) => React.createElement("option", { key: key, value: key }, label)))),
                    React.createElement("label", null,
                        "Respondent identifier type",
                        React.createElement("select", { value: choice.identifier_type, onChange: (event) => change({ identifier_type: event.target.value }) },
                            React.createElement("option", { value: "none" }, "None (team aggregates)"),
                            React.createElement("option", { value: "anonymous" }, "Anonymous code"),
                            React.createElement("option", { value: "employee" }, "Pseudonymous employee code"))),
                    React.createElement("label", null,
                        "Reporting period format",
                        React.createElement("select", { value: choice.period_format, onChange: (event) => change({ period_format: event.target.value }) },
                            React.createElement("option", { value: "quarter" }, "Quarter (2026-Q4)"),
                            React.createElement("option", { value: "iso_date" }, "Date (2026-10-01)"))),
                    React.createElement("label", null,
                        "Survey score scale",
                        React.createElement("select", { value: choice.score_scale, onChange: (event) => change({ score_scale: event.target.value }) },
                            React.createElement("option", { value: "0\u2013100" }, "0\u2013100"),
                            React.createElement("option", { value: "1\u20135" }, "1\u20135"))),
                    !choice.columns.instrument && React.createElement("label", null,
                        "Survey instrument",
                        React.createElement("select", { value: choice.instrument_id, onChange: (event) => change({ instrument_id: event.target.value }) },
                            React.createElement("option", { value: "" }, "Choose a registered instrument"),
                            b.instruments?.filter((instrument) => instrument.active).map((instrument) => React.createElement("option", { key: instrument.id, value: instrument.id },
                                instrument.name,
                                " \u00B7 ",
                                instrument.version))))),
                React.createElement("div", { className: "onboarding-mappings" }, source.fields.map(field => React.createElement("label", { key: field.key },
                    field.label,
                    React.createElement("select", { value: choice.columns[field.key] ?? '', onChange: (event) => change({ columns: { ...choice.columns, [field.key]: event.target.value || null } }) },
                        React.createElement("option", { value: "" }, "Not provided"),
                        source.headers.map(header => React.createElement("option", { key: header, value: header, disabled: source.private_columns.includes(header) },
                            header,
                            source.suggestions[field.key] === header ? ' · suggested' : '')))))),
                !!source.private_columns.length && React.createElement("p", null,
                    "Excluded personal fields \u00B7 ",
                    source.private_columns.join(', ')),
                React.createElement("details", null,
                    React.createElement("summary", null, "Match custom team or dimension labels"),
                    React.createElement(AliasEditor, { key: "teams", label: "Team", choices: b.teams.map(team => ({ id: team.id, label: team.name })), aliases: choice.team_aliases, onChange: team_aliases => change({ team_aliases }) }),
                    choice.profile === 'respondent_long' && React.createElement(AliasEditor, { key: "dimensions", label: "Dimension", choices: b.dimensions.map((name) => ({ id: dimensionKey(name), label: name })), aliases: choice.dimension_aliases, onChange: dimension_aliases => change({ dimension_aliases }) })),
                React.createElement("details", null,
                    React.createElement("summary", null, "Source record preview"),
                    React.createElement("p", null, "Source samples show populated field counts. Validation produces a team-level preview with values when the privacy thresholds are met."),
                    React.createElement("table", null,
                        React.createElement("thead", null,
                            React.createElement("tr", null,
                                React.createElement("th", null, "Source row"),
                                React.createElement("th", null, "Populated columns"))),
                        React.createElement("tbody", null, source.samples.map(sample => React.createElement("tr", { key: sample.record },
                            React.createElement("td", null, sample.record),
                            React.createElement("td", null,
                                sample.populated_fields,
                                " of ",
                                source.headers.length)))))),
                !file && React.createElement("label", null,
                    "Select the original file to validate again",
                    React.createElement("input", { type: "file", accept: datasetFileTypes, onChange: (event) => { setFile(event.target.files?.[0] ?? null); setConfirmed(false); } })),
                b.organization.synthetic && React.createElement("label", { className: "onboarding-check" },
                    React.createElement("input", { type: "checkbox", checked: choice.synthetic_confirmed, onChange: (event) => change({ synthetic_confirmed: event.target.checked }) }),
                    " This file contains only fictional demonstration data."),
                React.createElement("label", { className: "onboarding-check" },
                    React.createElement("input", { type: "checkbox", checked: confirmed, onChange: (event) => setConfirmed(event.target.checked) }),
                    " I confirm these mappings, including fields marked \u201CNot provided.\u201D Any aggregate survey scores have at least ",
                    b.minimum_cell_size,
                    " contributors per reported dimension."),
                React.createElement("button", { className: "button", type: "submit", disabled: !file || !confirmed || (b.organization.synthetic && !choice.synthetic_confirmed) }, "Validate and preview"))),
        saved && React.createElement("details", { open: !canEdit },
            React.createElement("summary", null, canEdit ? 'Saved mapping' : 'Confirmed mapping'),
            React.createElement("p", null,
                profiles[saved.profile],
                " \u00B7 Survey scale ",
                saved.score_scale,
                " \u00B7 ",
                saved.period_format === 'quarter' ? 'Quarter field' : 'Date converted to quarter'),
            React.createElement("dl", { className: "onboarding-facts" },
                source.fields.map(field => React.createElement("div", { key: field.key },
                    React.createElement("dt", null, field.label),
                    React.createElement("dd", null, saved.columns[field.key] ??
                        (field.key === 'instrument' && instrument ? instrument.name + ' · ' + instrument.version : 'Not provided')))),
                Object.entries(saved.team_aliases).map(([label, id]) => React.createElement("div", { key: 'team:' + label },
                    React.createElement("dt", null,
                        "Team alias \u00B7 ",
                        label),
                    React.createElement("dd", null, b.teams.find(team => team.id === id)?.name ?? 'Outside current scope'))),
                Object.entries(saved.dimension_aliases).map(([label, id]) => React.createElement("div", { key: 'dimension:' + label },
                    React.createElement("dt", null,
                        "Dimension alias \u00B7 ",
                        label),
                    React.createElement("dd", null, source.fields.find(field => field.key === id)?.label))))),
        report && React.createElement(ValidationReport, { report: report, source: source }),
        batch.status === 'validated' && (!canReview || batch.actor_id === b.user.id) && React.createElement("p", { className: "inline-note" }, "Ask another authorized reviewer to open this dataset and approve publication."),
        batch.status === 'validated' && canReview && batch.actor_id !== b.user.id && React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); approve(note.trim()); } },
            React.createElement("h3", null, "Approve publication"),
            React.createElement("p", null, "Approval adds new team-quarters to the dashboard and assistant. Existing observations remain in place."),
            React.createElement("label", null,
                "Review rationale",
                React.createElement("textarea", { required: true, minLength: 12, maxLength: 2000, value: note, onChange: (event) => setNote(event.target.value) })),
            React.createElement("button", { className: "button", type: "submit", disabled: busy || note.trim().length < 12 }, "Approve and publish")),
        React.createElement("details", null,
            React.createElement("summary", null, "Source lineage"),
            React.createElement("dl", { className: "onboarding-facts" },
                React.createElement("div", null,
                    React.createElement("dt", null, "File"),
                    React.createElement("dd", null, batch.filename)),
                React.createElement("div", null,
                    React.createElement("dt", null, "Uploaded"),
                    React.createElement("dd", null,
                        timestamp(batch.created_at),
                        " \u00B7 ",
                        batch.uploader)),
                batch.imported_at && React.createElement("div", null,
                    React.createElement("dt", null, "Published"),
                    React.createElement("dd", null,
                        timestamp(batch.imported_at),
                        " \u00B7 ",
                        batch.approver)),
                batch.review_note && React.createElement("div", null,
                    React.createElement("dt", null, "Approval rationale"),
                    React.createElement("dd", null, batch.review_note)),
                React.createElement("div", null,
                    React.createElement("dt", null, "File fingerprint"),
                    React.createElement("dd", { className: "onboarding-fingerprint" }, batch.sha256)))));
}
function AliasEditor({ label, choices, aliases, onChange }) {
    const [from, setFrom] = React.useState('');
    const [to, setTo] = React.useState('');
    return React.createElement("div", { className: "onboarding-alias" },
        React.createElement("div", { className: "form-grid" },
            React.createElement("label", null,
                label,
                " label in the file",
                React.createElement("input", { maxLength: 100, value: from, onChange: (event) => setFrom(event.target.value) })),
            React.createElement("label", null,
                "Registered ",
                label.toLowerCase(),
                React.createElement("select", { value: to, onChange: (event) => setTo(event.target.value) },
                    React.createElement("option", { value: "" }, "Choose a match"),
                    choices.map(item => React.createElement("option", { key: item.id, value: item.id }, item.label))))),
        React.createElement("button", { className: "button secondary", type: "button", disabled: !from.trim() || !to, onClick: () => { onChange({ ...aliases, [from.trim()]: to }); setFrom(''); setTo(''); } },
            "Add ",
            label.toLowerCase(),
            " match"),
        Object.entries(aliases).map(([key, value]) => React.createElement("div", { className: "onboarding-alias-row", key: key },
            React.createElement("span", null,
                key,
                " \u2192 ",
                choices.find(item => item.id === value)?.label ?? 'Outside current scope'),
            React.createElement("button", { className: "link", type: "button", onClick: () => onChange(Object.fromEntries(Object.entries(aliases).filter(([alias]) => alias !== key))) }, "Remove"))));
}
function ValidationReport({ report, source }) {
    const questions = report.questions.filter(item => item.available);
    const blocked = report.questions.filter(item => !item.available);
    return React.createElement("section", { className: "onboarding-result" },
        React.createElement("h3", null, "Validation and sample records"),
        React.createElement("p", null,
            report.released_rows,
            " eligible team-quarters \u00B7 ",
            report.protected_groups,
            " withheld groups \u00B7 ",
            report.protected_dimensions,
            " withheld dimension scores"),
        React.createElement("p", null,
            "Team-quarters need at least ",
            report.minimum_group_size,
            " eligible staff and survey responses. Respondent details and raw feedback stay out of the preview and published data."),
        !!report.error_count && React.createElement("div", { className: "inline-note amber" },
            React.createElement("strong", null,
                report.error_count,
                " issue",
                report.error_count === 1 ? '' : 's',
                " block publication"),
            React.createElement("ul", null, report.errors.map((issue, index) => React.createElement("li", { key: index },
                issue.record ? ('Source row ' + issue.record + ' · ') : '',
                issue.message))),
            report.error_count > report.errors.length && React.createElement("p", null,
                "Showing the first ",
                report.errors.length,
                " issues.")),
        !!report.samples.length && React.createElement("div", { className: "onboarding-table" },
            React.createElement("table", null,
                React.createElement("thead", null,
                    React.createElement("tr", null,
                        React.createElement("th", null, "Team"),
                        React.createElement("th", null, "Quarter"),
                        React.createElement("th", null, "Eligible staff"),
                        React.createElement("th", null, "Responses"),
                        React.createElement("th", null, "Engagement index"))),
                React.createElement("tbody", null, report.samples.map((sample, index) => React.createElement("tr", { key: index },
                    React.createElement("td", null, sample.team),
                    React.createElement("td", null, sample.period),
                    React.createElement("td", null, sample.headcount),
                    React.createElement("td", null, sample.responses),
                    React.createElement("td", null, sample.engagement == null ? 'Unavailable' : sample.engagement.toFixed(1) + ' points')))))),
        report.samples.some(sample => Object.keys(sample.measures ?? {}).length > 0) && React.createElement("details", null,
            React.createElement("summary", null, "Preview mapped measures"),
            report.samples.map((sample, index) => React.createElement("div", { key: index },
                React.createElement("h4", null,
                    sample.team,
                    " \u00B7 ",
                    sample.period),
                React.createElement("dl", { className: "onboarding-facts" }, Object.entries(sample.measures ?? {}).map(([key, value]) => React.createElement("div", { key: key },
                    React.createElement("dt", null, source.fields.find(field => field.key === key)?.label),
                    React.createElement("dd", null,
                        value.toLocaleString(),
                        measureUnits[key] ?? ' points'))))))),
        report.released_rows > 0 && React.createElement("details", null,
            React.createElement("summary", null, "Missing metric values"),
            React.createElement("ul", null, Object.entries(report.missing_metrics).map(([key, count]) => React.createElement("li", { key: key },
                source.fields.find(field => field.key === key)?.label ?? 'Engagement index',
                " \u00B7 ",
                count,
                " of ",
                report.released_rows,
                " team-quarters")))),
        React.createElement("h3", null, "Questions this dataset can answer"),
        questions.length ? React.createElement("ul", null, questions.map(item => React.createElement("li", { key: item.question }, item.question))) : React.createElement("p", null, "Finish validation with at least one eligible team-quarter to release answers from this batch."),
        React.createElement("details", null,
            React.createElement("summary", null,
                "What needs more data (",
                blocked.length,
                ")"),
            React.createElement("ul", { className: "onboarding-questions" }, blocked.map(item => React.createElement("li", { key: item.question },
                React.createElement("strong", null, item.question),
                React.createElement("p", null, item.requirements))))));
}
//# sourceMappingURL=onboarding.js.map