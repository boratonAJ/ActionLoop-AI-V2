import { api, post, useQuery } from './api.js';
import { useStore, refresh } from './store.js';
import { DataTable, LineChart, ReadableValue, fieldLabel, fmt } from './charts.js';
const editors = ['org_admin', 'platform_admin', 'people_analyst', 'hr_partner'];
const reviewers = ['org_admin', 'platform_admin', 'approver', 'hr_partner'];
const financeLabels = { cash_saving: 'Cash savings', cost_avoidance: 'Cost avoidance', capacity_value: 'Capacity value', intervention_cost: 'Intervention costs' };
const trialMethods = { cluster_randomized: 'Randomized team trial', difference_in_differences: 'Difference-in-differences' };
const currency = new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD' });
const unitPrice = new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD', maximumFractionDigits: 6 });
function ledgerAmount(value, formatter) {
    return (typeof value === 'number' || (typeof value === 'string' && value.trim())) && Number.isFinite(Number(value)) ? formatter.format(Number(value)) : 'Unavailable';
}
function sourceRequestKey() {
    return typeof crypto.randomUUID === 'function' ? crypto.randomUUID() : 'source-' + Array.from(crypto.getRandomValues(new Uint8Array(16)), v => v.toString(16).padStart(2, '0')).join('');
}
function localTime(value) {
    const time = new Date(value);
    return Number.isNaN(time.getTime()) ? 'Date unavailable' : time.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
}
function useAction() {
    const [busy, setBusy] = React.useState(false), [message, setMessage] = React.useState('');
    return { busy, message, run: async (fn, write = true) => {
            setBusy(true);
            setMessage('');
            try {
                await fn();
                if (write)
                    refresh();
                setMessage(write ? 'Record saved.' : 'Inputs ready for review.');
            }
            catch (e) {
                setMessage(e.message);
            }
            finally {
                setBusy(false);
            }
        } };
}
function Message({ a }) {
    return a.busy || a.message ? React.createElement("p", { role: "status", className: "inline-note" }, a.busy ? 'Processing the request…' : a.message) : null;
}
function isRecord(value) {
    return !!value && typeof value === 'object' && !Array.isArray(value);
}
function isTrialInput(value) {
    const protocol = value.protocol;
    return isRecord(protocol) && ['design', 'outcome_name', 'outcome_unit', 'assignment_document', 'implementation_evidence', 'assumptions'].every(key => typeof protocol[key] === 'string') &&
        typeof protocol.intervention_start === 'number' && Array.isArray(value.observations) && value.observations.every((row) => isRecord(row) && typeof row.team_id === 'string' && typeof row.period === 'number' && typeof row.outcome === 'number' && typeof row.treated === 'boolean');
}
function isLedgerInput(value) {
    return typeof value.experiment_id === 'string' && Array.isArray(value.lines) && value.lines.every((line) => isRecord(line) && ['kind', 'description', 'date', 'source_reference'].every(key => typeof line[key] === 'string') &&
        ['quantity', 'unit_amount_usd', 'booked_amount_usd'].every(key => ['string', 'number'].includes(typeof line[key])));
}
function InputFile({ label, disabled, parse, onLoad }) {
    const [error, setError] = React.useState('');
    return React.createElement("div", { className: "form-stack" },
        React.createElement("label", null,
            label,
            React.createElement("input", { type: "file", accept: ".json,application/json", "aria-label": label, disabled: disabled, onChange: async (e) => {
                    const file = e.currentTarget.files?.[0];
                    e.currentTarget.value = '';
                    if (!file)
                        return;
                    setError('');
                    if (file.size >= 5_000_000) {
                        setError('Select a data file smaller than 5 MB.');
                        return;
                    }
                    try {
                        const value = JSON.parse(await file.text());
                        if (!isRecord(value) || typeof value.title !== 'string' || !parse(value))
                            throw new Error();
                        onLoad(value);
                    }
                    catch {
                        setError('This file does not contain the expected title and records. Check the file and try again.');
                    }
                } })),
        error && React.createElement("p", { role: "alert" }, error));
}
function StructuredInputEditor({ label, value, disabled, parse, onApply }) {
    const [draft, setDraft] = React.useState(() => JSON.stringify(value, null, 2)), [error, setError] = React.useState('');
    React.useEffect(() => { setDraft(JSON.stringify(value, null, 2)); setError(''); }, [value]);
    return React.createElement("details", { className: "structured-input-editor" },
        React.createElement("summary", null, label),
        React.createElement("p", null, "Edit the protocol or source records before saving. Applying edits updates this form; server-side validation still runs when you submit it."),
        React.createElement("label", null,
            label,
            " (JSON)",
            React.createElement("textarea", { className: "json-editor", rows: 14, spellCheck: false, disabled: disabled, value: draft, onChange: (event) => setDraft(event.currentTarget.value) })),
        error && React.createElement("p", { role: "alert" }, error),
        React.createElement("button", { type: "button", className: "button secondary", disabled: disabled, onClick: () => {
                setError('');
                if (new Blob([draft]).size >= 5_000_000) {
                    setError('Keep the input smaller than 5 MB.');
                    return;
                }
                try {
                    const edited = JSON.parse(draft);
                    if (!isRecord(edited) || typeof edited.title !== 'string' || !parse(edited))
                        throw new Error();
                    onApply(edited);
                }
                catch {
                    setError('Use a valid JSON object with the required title and source records. Your previously loaded values are unchanged.');
                }
            } }, "Apply input edits"));
}
function ReviewButton({ path, record, b, a }) {
    const author = record.creator_id ?? record.actor_id;
    if (record.review_eligible === false)
        return React.createElement("p", { className: "inline-note amber" }, record.review_eligibility_reason ?? 'Registered source provenance is required before independent review.');
    return reviewers.includes(b.user.role) && author !== b.user.id ? React.createElement("div", { className: "button-row" }, [true, false].map(approve => React.createElement("button", { key: String(approve), disabled: a.busy, className: "button secondary", onClick: () => {
            const note = window.prompt('Enter your independent review rationale.');
            if (note)
                a.run(() => post(path, { approve, note }));
        } }, approve ? 'Approve reviewed record' : 'Reject record'))) : React.createElement("p", { className: "source-note" }, "A separate authorized reviewer can record a decision.");
}
function SourceRunDetails({ report }) {
    const validation = report.row_report ?? [];
    const events = report.events ?? [];
    const baselineCount = Object.keys(report.baseline_hashes ?? {}).length;
    return React.createElement("details", null,
        React.createElement("summary", null, "Validation and corrections"),
        React.createElement("dl", { className: "plain-details" },
            React.createElement("dt", null, "Rows received"),
            React.createElement("dd", null, report.total),
            React.createElement("dt", null, "Team-quarter records checked for corrections"),
            React.createElement("dd", null, baselineCount),
            report.publication_date && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Publication"),
                React.createElement("dd", null,
                    report.publication_date,
                    " \u00B7 ",
                    report.inserted,
                    " new \u00B7 ",
                    report.updated,
                    " corrected"))),
        validation.length > 0 && React.createElement(DataTable, { rows: validation.map(r => ({ ...r, status: fieldLabel(r.status) })), summary: "View row checks", columns: [{ key: 'row', label: 'Row' }, { key: 'status', label: 'Status' }, { key: 'message', label: 'Validation note' }] }),
        events.length > 0 && React.createElement(DataTable, { rows: events, summary: "View source events", columns: [{ key: 'event_id', label: 'Event reference' }, { key: 'source_revision', label: 'Source revision' }] }));
}
export function SourceSystems({ b }) {
    const s = useStore(), a = useAction(), sources = useQuery('/connectors', s.refreshTick);
    const admin = ['org_admin', 'platform_admin'].includes(b.user.role);
    const registry = useQuery(admin ? '/connectors/registry' : null, s.refreshTick);
    const [selected, setSelected] = React.useState(''), [kind, setKind] = React.useState(b.organization.synthetic ? 'simulator' : 'rest');
    const [name, setName] = React.useState('Contact-center source feed'), [key, setKey] = React.useState(b.organization.synthetic ? 'synthetic-contact-center' : '');
    const chosen = selected || (sources.data ?? [])[0]?.id;
    const runs = useQuery(chosen ? `/connectors/${chosen}/runs` : null, s.refreshTick);
    return React.createElement(React.Fragment, null,
        React.createElement("section", { className: "panel" },
            React.createElement("h2", null, "Source systems & synchronization"),
            React.createElement("p", null, "Review imported rows before publishing them. Corrections retain a record of the previous values."),
            admin && React.createElement("form", { className: "form-stack", onSubmit: (e) => {
                    e.preventDefault();
                    a.run(async () => {
                        const connector = await post('/connectors', { name, kind, source_key: key });
                        setSelected(connector.id);
                    });
                } },
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Name",
                        React.createElement("input", { value: name, required: true, onChange: (e) => setName(e.target.value) })),
                    React.createElement("label", null,
                        "Adapter",
                        React.createElement("select", { value: kind, onChange: (e) => { setKind(e.target.value); setKey(e.target.value === 'simulator' ? 'synthetic-contact-center' : registry.data?.sources?.[0] ?? ''); } },
                            b.organization.synthetic && React.createElement("option", { value: "simulator" }, "Fictional source feed"),
                            React.createElement("option", { value: "rest" }, "Registered HTTPS source"))),
                    React.createElement("label", null,
                        "Registered source key",
                        React.createElement("input", { value: key, required: true, onChange: (e) => setKey(e.target.value) }))),
                kind === 'rest' && React.createElement("small", null, registry.data?.sources?.length ? `Available keys · ${registry.data.sources.join(', ')}` : 'An administrator must configure a registered source on the server.'),
                React.createElement("button", { className: "button", disabled: a.busy }, "Add source connector")),
            React.createElement(Message, { a: a }),
            sources.error && React.createElement("p", { role: "alert" }, sources.error),
            React.createElement("div", { className: "button-row" }, (sources.data ?? []).map(c => React.createElement("button", { key: c.id, className: 'button ' + (c.id === chosen ? '' : 'secondary'), onClick: () => setSelected(c.id) },
                c.name,
                " \u00B7 ",
                c.checkpoint ? 'Previously synchronized' : 'Ready to import'))),
            chosen && editors.includes(b.user.role) && React.createElement("button", { className: "button", disabled: a.busy, onClick: () => a.run(() => post(`/connectors/${chosen}/pull`, { idempotency_key: sourceRequestKey() })) }, "Pull next source page")),
        runs.error && React.createElement("p", { role: "alert" }, runs.error),
        (runs.data ?? []).map(r => React.createElement("section", { className: "panel", key: r.id },
            React.createElement("h3", null,
                "Source run \u00B7 ",
                r.status),
            React.createElement("p", null,
                r.report.accepted,
                " accepted \u00B7 ",
                r.report.rejected,
                " rejected \u00B7 ",
                fieldLabel(r.report.data_classification),
                " \u00B7 ",
                localTime(r.created_at)),
            React.createElement(SourceRunDetails, { report: r.report }),
            admin && r.status === 'staged' && React.createElement("button", { className: "button", disabled: a.busy || r.report.rejected > 0, onClick: () => {
                    if (window.confirm('Publish the validated source rows and record any corrections?'))
                        a.run(() => post(`/connectors/runs/${r.id}/publish`));
                } }, "Publish validated source page"))));
}
function TrialProtocol({ protocol }) {
    return React.createElement("dl", { className: "plain-details" },
        React.createElement("dt", null, "Trial design"),
        React.createElement("dd", null, trialMethods[protocol.design] ?? fieldLabel(protocol.design)),
        React.createElement("dt", null, "Outcome"),
        React.createElement("dd", null,
            protocol.outcome_name,
            " \u00B7 ",
            protocol.outcome_unit,
            " \u00B7 ",
            protocol.lower_is_better ? 'Lower values are better' : 'Higher values are better'),
        React.createElement("dt", null, "First intervention period"),
        React.createElement("dd", null, protocol.intervention_start),
        React.createElement("dt", null, "Assignment evidence"),
        React.createElement("dd", null, protocol.assignment_document),
        React.createElement("dt", null, "Implementation evidence"),
        React.createElement("dd", null, protocol.implementation_evidence),
        React.createElement("dt", null, "Assumptions"),
        React.createElement("dd", null, protocol.assumptions),
        React.createElement("dt", null, "Pre-registered design"),
        React.createElement("dd", null, protocol.preregistered ? 'Yes' : 'No'));
}
function TrialDetails({ record }) {
    const r = record.result;
    return React.createElement("details", null,
        React.createElement("summary", null, "Trial design, uncertainty and review"),
        React.createElement(TrialProtocol, { protocol: record.protocol }),
        React.createElement(DataTable, { rows: [
                { group: 'Target teams', baseline: r.treated_baseline, followup: r.treated_followup },
                { group: 'Comparison teams', baseline: r.control_baseline, followup: r.control_followup },
            ], summary: "View baseline and follow-up values", columns: [{ key: 'group', label: 'Group' }, { key: 'baseline', label: 'Baseline average' }, { key: 'followup', label: 'Follow-up average' }] }),
        React.createElement("dl", { className: "plain-details" },
            React.createElement("dt", null, "Baseline periods"),
            React.createElement("dd", null, r.baseline_periods?.join(', ')),
            React.createElement("dt", null, "Follow-up periods"),
            React.createElement("dd", null, r.followup_periods?.join(', ')),
            r.baseline_placebo != null && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Baseline placebo estimate"),
                React.createElement("dd", null,
                    fmt(r.baseline_placebo.effect, 3),
                    " \u00B7 95% interval ",
                    r.baseline_placebo.interval_95?.map((x) => fmt(x, 3)).join(' to '),
                    " \u00B7 p-value ",
                    fmt(r.baseline_placebo.p_value, 4),
                    React.createElement("p", null, r.baseline_placebo.warning))),
            r.pretrend_slope_difference != null && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Difference in baseline slopes"),
                React.createElement("dd", null,
                    fmt(r.pretrend_slope_difference, 3),
                    " \u00B7 95% interval ",
                    r.pretrend_interval_95?.map((x) => fmt(x, 3)).join(' to '))),
            r.leave_one_team_out_range && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Effect range when omitting one team at a time"),
                React.createElement("dd", null, r.leave_one_team_out_range.map((x) => fmt(x, 3)).join(' to '))),
            record.review_note && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Reviewer rationale"),
                React.createElement("dd", null, record.review_note))),
        r.limitations?.length > 0 && React.createElement("ul", null, r.limitations.map((item) => React.createElement("li", { key: item }, item))),
        React.createElement("details", null,
            React.createElement("summary", null, "Complete calculation record"),
            React.createElement(ReadableValue, { value: r })));
}
export function TrialWorkbench({ b }) {
    const s = useStore(), a = useAction(), records = useQuery('/experiments', s.refreshTick);
    const [input, setInput] = React.useState(null), [scenario, setScenario] = React.useState('beneficial');
    return React.createElement(React.Fragment, null,
        React.createElement("section", { className: "panel" },
            React.createElement("h2", null, "Multi-team impact evaluation"),
            React.createElement("p", null, "Compare outcomes across target and comparison teams. Review how teams were assigned and how sensitive the estimate is to the design."),
            editors.includes(b.user.role) && React.createElement(React.Fragment, null,
                b.organization.synthetic && React.createElement("div", { className: "button-row" },
                    React.createElement("select", { "aria-label": "Trial simulation scenario", value: scenario, onChange: (e) => setScenario(e.target.value) },
                        React.createElement("option", { value: "beneficial" }, "Beneficial intervention"),
                        React.createElement("option", { value: "null" }, "No intervention effect"),
                        React.createElement("option", { value: "harmful" }, "Harmful intervention")),
                    React.createElement("button", { className: "button secondary", disabled: a.busy, onClick: () => a.run(async () => setInput(await api('/experiments/template?scenario=' + scenario)), false) }, "Load synthetic trial")),
                React.createElement(InputFile, { label: "Import a trial data file", disabled: a.busy, parse: isTrialInput, onLoad: setInput }),
                input && React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); a.run(() => post('/experiments', input)); } },
                    React.createElement("label", null,
                        "Trial title",
                        React.createElement("input", { value: input.title, required: true, minLength: 6, maxLength: 160, onChange: (e) => setInput({ ...input, title: e.target.value }) })),
                    React.createElement("details", null,
                        React.createElement("summary", null, "Review the trial inputs"),
                        React.createElement(TrialProtocol, { protocol: input.protocol })),
                    React.createElement("p", null,
                        input.observations.length.toLocaleString(),
                        " team-period observations loaded."),
                    React.createElement(DataTable, { rows: input.observations.slice(0, 10).map((row) => ({ team: b.teams.find(team => team.id === row.team_id)?.name ?? 'Team name unavailable', period: row.period, group: row.treated ? 'Target' : 'Comparison', outcome: row.outcome })), summary: "Preview the first 10 observations", columns: [{ key: 'team', label: 'Team' }, { key: 'period', label: 'Period' }, { key: 'group', label: 'Group' }, { key: 'outcome', label: 'Observed outcome' }] }),
                    React.createElement(StructuredInputEditor, { label: "Edit trial inputs", value: input, disabled: a.busy, parse: isTrialInput, onApply: setInput }),
                    React.createElement("button", { className: "button", disabled: a.busy }, "Calculate & save trial"))),
            React.createElement(Message, { a: a }),
            records.error && React.createElement("p", { role: "alert" }, records.error)),
        (records.data ?? []).map(r => React.createElement("section", { className: "panel", key: r.id },
            React.createElement("h3", null, r.title),
            React.createElement("p", null,
                React.createElement("b", null, r.state),
                " \u00B7 ",
                r.result.synthetic ? 'Fictional demonstration' : 'Organizational data',
                " \u00B7 ",
                trialMethods[r.result.method] ?? fieldLabel(r.result.method),
                " \u00B7 ",
                r.result.treated_team_count,
                " target teams \u00B7 ",
                r.result.comparison_team_count,
                " comparison teams"),
            React.createElement("div", { className: "metric-grid four" },
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "Estimated effect"),
                    React.createElement("strong", null, fmt(r.result.effect, 3))),
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "95% uncertainty interval"),
                    React.createElement("strong", null, r.result.confidence_interval_95.map((x) => fmt(x, 3)).join(' to '))),
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "p-value"),
                    React.createElement("strong", null, r.result.p_value.toPrecision(3))),
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "Units"),
                    React.createElement("strong", null, r.result.unit))),
            React.createElement(LineChart, { data: r.result.trend, series: [{ key: 'treated', label: 'Target teams' }, { key: 'comparison', label: 'Comparison teams' }], title: "Trial outcomes by reporting period", sharedScale: true }),
            React.createElement(TrialDetails, { record: r }),
            r.state === 'calculated' && React.createElement(ReviewButton, { path: `/experiments/${r.id}/review`, record: r, b: b, a: a }))));
}
function LedgerLines({ lines, preview = false }) {
    return React.createElement(DataTable, { rows: (preview ? lines.slice(0, 10) : lines).map(line => ({ ...line, kind: financeLabels[line.kind] ?? fieldLabel(line.kind), unit: ledgerAmount(line.unit_amount_usd, unitPrice), amount: ledgerAmount(line.booked_amount_usd, currency) })), summary: preview ? 'Preview the first 10 ledger lines' : 'View source ledger lines', columns: [{ key: 'description', label: 'Description' }, { key: 'kind', label: 'Category' }, { key: 'date', label: 'Date' }, { key: 'quantity', label: 'Quantity' }, { key: 'unit', label: 'Unit amount' }, { key: 'amount', label: 'Booked amount' }, { key: 'source_line_id', label: 'Source line ID' }, { key: 'source_reference', label: 'Source reference' }, { key: 'source_document_id', label: 'Source document' }] });
}
export function BenefitLedger({ b }) {
    const s = useStore(), a = useAction(), trials = useQuery('/experiments', s.refreshTick), records = useQuery('/benefits', s.refreshTick);
    const [input, setInput] = React.useState(null), [selected, setSelected] = React.useState('');
    const reviewed = (trials.data ?? []).filter(r => r.state === 'reviewed'), chosen = selected || reviewed[0]?.id;
    return React.createElement(React.Fragment, null,
        React.createElement("section", { className: "panel" },
            React.createElement("h2", null, "Finance reconciliation & claim review"),
            React.createElement("p", null, "Review quantities, unit costs and booked amounts. The ledger tracks cash savings, cost avoidance, capacity value and intervention costs in separate categories."),
            editors.includes(b.user.role) && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "button-row" },
                    React.createElement("select", { "aria-label": "Reviewed trial for benefit ledger", value: chosen ?? '', onChange: (e) => setSelected(e.target.value) },
                        React.createElement("option", { value: "" }, "Choose a reviewed trial"),
                        reviewed.map(r => React.createElement("option", { key: r.id, value: r.id }, r.title))),
                    b.organization.synthetic && React.createElement("button", { className: "button secondary", disabled: !chosen || a.busy, onClick: () => a.run(async () => setInput(await api('/benefits/template/' + chosen)), false) }, "Load synthetic cost ledger")),
                React.createElement(InputFile, { label: "Import a source ledger file", disabled: a.busy, parse: isLedgerInput, onLoad: value => { setInput(value); setSelected(value.experiment_id); } }),
                input && React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); a.run(() => post('/benefits', input)); } },
                    React.createElement("label", null,
                        "Ledger title",
                        React.createElement("input", { value: input.title, required: true, minLength: 6, maxLength: 160, onChange: (e) => setInput({ ...input, title: e.target.value }) })),
                    React.createElement("p", null,
                        input.lines.length.toLocaleString(),
                        " ledger lines loaded \u00B7 ",
                        reviewed.find(r => r.id === input.experiment_id)?.title ?? 'Reviewed trial from the imported file'),
                    React.createElement(LedgerLines, { lines: input.lines, preview: true }),
                    React.createElement(StructuredInputEditor, { label: "Edit ledger inputs", value: input, disabled: a.busy, parse: isLedgerInput, onApply: value => { setInput(value); setSelected(value.experiment_id); } }),
                    React.createElement("button", { className: "button", disabled: a.busy }, "Reconcile & submit ledger"))),
            React.createElement(Message, { a: a }),
            records.error && React.createElement("p", { role: "alert" }, records.error)),
        (records.data ?? []).map(r => React.createElement("section", { className: "panel", key: r.id },
            React.createElement("h3", null, r.title),
            React.createElement("p", null,
                React.createElement("b", null, r.state),
                " \u00B7 ",
                r.result.synthetic ? 'Fictional financial evidence' : 'Organizational source records',
                " \u00B7 USD"),
            React.createElement("div", { className: "definition-grid" },
                Object.entries(r.result.totals).map(([key, value]) => React.createElement("div", { key: key },
                    React.createElement("span", null, financeLabels[key] ?? fieldLabel(key)),
                    React.createElement("strong", null, currency.format(Number(value))))),
                React.createElement("div", null,
                    React.createElement("span", null, "Reported net cash benefit"),
                    React.createElement("strong", null, currency.format(Number(r.result.reported_net_cash_benefit_usd)))),
                React.createElement("div", null,
                    React.createElement("span", null, "Reported cash ROI"),
                    React.createElement("strong", null,
                        r.result.reported_cash_roi_percent,
                        "%"))),
            React.createElement("p", { className: "inline-note amber" }, r.result.interpretation),
            React.createElement("details", null,
                React.createElement("summary", null, "Source lines and review"),
                React.createElement(LedgerLines, { lines: r.lines }),
                r.review_note && React.createElement("dl", { className: "plain-details" },
                    React.createElement("dt", null, "Reviewer rationale"),
                    React.createElement("dd", null, r.review_note)),
                r.result.limitations?.length > 0 && React.createElement("ul", null, r.result.limitations.map((item) => React.createElement("li", { key: item }, item))),
                React.createElement("details", null,
                    React.createElement("summary", null, "Complete reconciliation record"),
                    React.createElement(ReadableValue, { value: r.result }))),
            r.state === 'submitted' && React.createElement(ReviewButton, { path: `/benefits/${r.id}/review`, record: r, b: b, a: a }))));
}
export function DeploymentStatus() {
    const s = useStore(), r = useQuery('/deployment/status', s.refreshTick), data = r.data;
    return React.createElement("section", { className: "panel" },
        React.createElement("h2", null, "Deployment capabilities"),
        r.error ? React.createElement("p", { role: "alert" }, r.error) : r.loading ? React.createElement("p", { role: "status" }, "Loading configuration\u2026") : data && React.createElement(React.Fragment, null,
            React.createElement("dl", { className: "plain-details" },
                React.createElement("dt", null, "Version and environment"),
                React.createElement("dd", null,
                    data.release,
                    " \u00B7 ",
                    fieldLabel(data.environment)),
                React.createElement("dt", null, "Database and background jobs"),
                React.createElement("dd", null,
                    data.database === 'sqlite' ? 'SQLite' : fieldLabel(data.database),
                    " \u00B7 ",
                    fieldLabel(data.job_backend)),
                React.createElement("dt", null, "Organization data"),
                React.createElement("dd", null, data.organization_synthetic ? 'Fictional demonstration' : 'Organizational records'),
                React.createElement("dt", null, "Live AI"),
                React.createElement("dd", null, data.live_model_configured ? (data.live_model || 'Configured') : 'Disabled'),
                React.createElement("dt", null, "Guidance retrieval"),
                React.createElement("dd", null, data.embedding_error ?? (data.embedding?.semantic ? 'Keywords and local semantic matching' : 'Local keyword matching')),
                React.createElement("dt", null, "HTTPS-only session cookies"),
                React.createElement("dd", null, data.secure_cookie ? 'Enabled' : 'Local session configuration'),
                React.createElement("dt", null, "Saved observations"),
                React.createElement("dd", null, Number(data.observations).toLocaleString())),
            React.createElement("details", null,
                React.createElement("summary", null, "Operational acceptance details"),
                React.createElement(ReadableValue, { value: data })),
            React.createElement("button", { className: "button secondary", onClick: r.reload }, "Refresh capability status")));
}
//# sourceMappingURL=platform.js.map