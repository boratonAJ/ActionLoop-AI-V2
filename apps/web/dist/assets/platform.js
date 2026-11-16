import { api, post, useQuery } from './api.js';
import { useStore, refresh } from './store.js';
import { LineChart } from './charts.js';
function sourceRequestKey() { if (typeof crypto.randomUUID === 'function')
    return crypto.randomUUID(); return 'source-' + Array.from(crypto.getRandomValues(new Uint8Array(16)), v => v.toString(16).padStart(2, '0')).join(''); }
const editors = ['org_admin', 'platform_admin', 'people_analyst', 'hr_partner'];
const reviewers = ['org_admin', 'platform_admin', 'approver', 'hr_partner'];
function useAction() { const [busy, setBusy] = React.useState(false), [message, setMessage] = React.useState(''); return { busy, message, run: async (fn, write = true) => { setBusy(true); setMessage(''); try {
        await fn();
        if (write)
            refresh();
        setMessage(write ? 'Completed. The record and audit event have been saved.' : 'Inputs loaded for review. They have not been submitted or saved.');
    }
    catch (e) {
        setMessage(e.message);
    }
    finally {
        setBusy(false);
    } } }; }
function Message({ a }) { return React.createElement("p", { role: "status", className: "inline-note" }, a.busy ? 'Processing the authorized request…' : a.message); }
function JsonInput({ value, onChange, label }) { return React.createElement("label", null,
    label,
    React.createElement("textarea", { "aria-label": label, rows: 16, className: "json-editor", spellCheck: false, value: value, onChange: (e) => onChange(e.target.value) }),
    React.createElement("input", { type: "file", accept: ".json,application/json", "aria-label": 'Load ' + label, onChange: async (e) => { const file = e.target.files?.[0]; if (file && file.size < 5000000)
            onChange(await file.text()); } })); }
function ReviewButton({ path, record, b, a }) { const author = record.creator_id ?? record.actor_id; return reviewers.includes(b.user.role) && author !== b.user.id ? React.createElement("div", { className: "button-row" }, [true, false].map(approve => React.createElement("button", { key: String(approve), disabled: a.busy, className: "button secondary", onClick: () => { const note = window.prompt('Independent review rationale (minimum 10 characters):'); if (note)
        a.run(() => post(path, { approve, note })); } }, approve ? 'Approve reviewed record' : 'Reject record'))) : React.createElement("p", { className: "source-note" }, "Sign in as a different authorized reviewer to record an independent decision."); }
export function SourceSystems({ b }) {
    const s = useStore(), a = useAction(), sources = useQuery('/connectors', s.refreshTick), registry = useQuery('/connectors/registry', s.refreshTick), [selected, setSelected] = React.useState(''), [kind, setKind] = React.useState('simulator'), [name, setName] = React.useState('Contact-center source feed'), [key, setKey] = React.useState('synthetic-contact-center');
    const chosen = selected || (sources.data ?? [])[0]?.id;
    const runs = useQuery(chosen ? `/connectors/${chosen}/runs` : null, s.refreshTick);
    const admin = ['org_admin', 'platform_admin'].includes(b.user.role);
    return React.createElement(React.Fragment, null,
        React.createElement("section", { className: "panel" },
            React.createElement("h2", null, "Source systems & incremental synchronization"),
            React.createElement("p", null, "Read source events, inspect accepted and rejected rows, then publish. Corrections preserve prior values; checkpoints move only after successful publication."),
            admin && React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); a.run(async () => { const c = await post('/connectors', { name, kind, source_key: key }); setSelected(c.id); }); } },
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Name",
                        React.createElement("input", { value: name, required: true, onChange: (e) => setName(e.target.value) })),
                    React.createElement("label", null,
                        "Adapter",
                        React.createElement("select", { value: kind, onChange: (e) => { setKind(e.target.value); setKey(e.target.value === 'simulator' ? 'synthetic-contact-center' : registry.data?.sources?.[0] ?? ''); } },
                            b.organization.synthetic && React.createElement("option", { value: "simulator" }, "Synthetic source-system API"),
                            React.createElement("option", { value: "rest" }, "Registered HTTPS source"))),
                    React.createElement("label", null,
                        "Operator source key",
                        React.createElement("input", { value: key, required: true, onChange: (e) => setKey(e.target.value) }))),
                React.createElement("small", null,
                    "Registered source keys: ",
                    registry.data?.sources?.join(', ') || 'None. Install the private server-side source registry for real systems.'),
                React.createElement("button", { className: "button", disabled: a.busy }, "Add source connector")),
            React.createElement(Message, { a: a }),
            sources.error && React.createElement("p", { role: "alert" }, sources.error),
            React.createElement("div", { className: "button-row" }, (sources.data ?? []).map(c => React.createElement("button", { key: c.id, className: 'button ' + (c.id === chosen ? '' : 'secondary'), onClick: () => setSelected(c.id) },
                c.name,
                " \u00B7 cursor ",
                c.checkpoint || 'start'))),
            chosen && editors.includes(b.user.role) && React.createElement("button", { className: "button", disabled: a.busy, onClick: () => a.run(() => post(`/connectors/${chosen}/pull`, { idempotency_key: sourceRequestKey() })) }, "Pull next source page")),
        (runs.data ?? []).map(r => React.createElement("section", { className: "panel", key: r.id },
            React.createElement("h3", null,
                "Source run \u00B7 ",
                r.status),
            React.createElement("p", null,
                r.report.accepted,
                " accepted / ",
                r.report.rejected,
                " rejected \u00B7 ",
                r.report.data_classification,
                " \u00B7 ",
                r.created_at),
            React.createElement("p", null,
                "Payload fingerprint: ",
                React.createElement("code", null, r.payload_hash)),
            React.createElement("details", null,
                React.createElement("summary", null, "Inspect row validation and correction baseline"),
                React.createElement("pre", null, JSON.stringify(r.report, null, 2))),
            admin && r.status === 'staged' && React.createElement("button", { className: "button", disabled: a.busy || r.report.rejected > 0, onClick: () => { if (window.confirm('Publish all valid source rows? Corrections will be versioned and old qualitative aggregates invalidated.'))
                    a.run(() => post(`/connectors/runs/${r.id}/publish`)); } }, "Publish validated source page"))));
}
export function TrialWorkbench({ b }) {
    const s = useStore(), a = useAction(), records = useQuery('/experiments', s.refreshTick), [input, setInput] = React.useState(''), [scenario, setScenario] = React.useState('beneficial');
    const editor = editors.includes(b.user.role);
    return React.createElement(React.Fragment, null,
        React.createElement("section", { className: "panel" },
            React.createElement("h2", null, "Multi-team impact evaluation"),
            React.createElement("p", null, "Randomized team pilots and common-start difference-in-differences use independent team clusters, confidence intervals, baseline placebos and leave-one-team-out sensitivity. Design assumptions remain explicit."),
            editor && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "button-row" }, b.organization.synthetic && React.createElement(React.Fragment, null,
                    React.createElement("select", { "aria-label": "Trial simulation scenario", value: scenario, onChange: (e) => setScenario(e.target.value) },
                        React.createElement("option", { value: "beneficial" }, "Beneficial intervention"),
                        React.createElement("option", { value: "null" }, "No intervention effect"),
                        React.createElement("option", { value: "harmful" }, "Harmful intervention")),
                    React.createElement("button", { className: "button secondary", disabled: a.busy, onClick: () => a.run(async () => setInput(JSON.stringify(await api('/experiments/template?scenario=' + scenario), null, 2)), false) }, "Load synthetic trial"))),
                React.createElement(JsonInput, { label: "Trial protocol and team-period observations (JSON)", value: input, onChange: setInput }),
                React.createElement("button", { className: "button", disabled: a.busy || !input, onClick: () => a.run(() => post('/experiments', JSON.parse(input))) }, "Calculate & save trial")),
            React.createElement(Message, { a: a }),
            records.error && React.createElement("p", { role: "alert" }, records.error)),
        (records.data ?? []).map(r => React.createElement("section", { className: "panel", key: r.id },
            React.createElement("h3", null, r.title),
            React.createElement("p", null,
                React.createElement("b", null, r.state),
                " \u00B7 ",
                r.result.synthetic ? 'Synthetic trial' : 'Organizational data',
                " \u00B7 ",
                r.result.method,
                " \u00B7 ",
                r.result.treated_team_count,
                " treated / ",
                r.result.comparison_team_count,
                " comparison teams"),
            React.createElement("div", { className: "metric-grid four" },
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "Estimated effect"),
                    React.createElement("strong", null, r.result.effect.toFixed(3))),
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "95% interval"),
                    React.createElement("strong", null, r.result.confidence_interval_95.map((x) => x.toFixed(3)).join(' to '))),
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "p-value"),
                    React.createElement("strong", null, r.result.p_value.toPrecision(3))),
                React.createElement("div", { className: "metric-box" },
                    React.createElement("span", null, "Units"),
                    React.createElement("strong", null, r.result.unit))),
            React.createElement(LineChart, { data: r.result.trend, series: [{ key: 'treated', label: 'Treated teams' }, { key: 'comparison', label: 'Comparison teams' }], title: "Trial outcomes by reporting period", sharedScale: true }),
            React.createElement("p", { className: "inline-note amber" }, r.result.synthetic ? 'This exercises the real estimator on fictional outcomes; it is not organizational impact.' : 'Interpret the estimate conditional on assignment, measurement and counterfactual assumptions.'),
            React.createElement("details", null,
                React.createElement("summary", null, "Design, uncertainty and reproducibility"),
                React.createElement("pre", null, JSON.stringify({ protocol: r.protocol, result: r.result, input_sha256: r.input_hash, review_note: r.review_note }, null, 2))),
            r.state === 'calculated' && React.createElement(ReviewButton, { path: `/experiments/${r.id}/review`, record: r, b: b, a: a }))));
}
export function BenefitLedger({ b }) {
    const s = useStore(), a = useAction(), trials = useQuery('/experiments', s.refreshTick), records = useQuery('/benefits', s.refreshTick), [input, setInput] = React.useState(''), [selected, setSelected] = React.useState('');
    const reviewed = (trials.data ?? []).filter(r => r.state === 'reviewed'), chosen = selected || reviewed[0]?.id;
    return React.createElement(React.Fragment, null,
        React.createElement("section", { className: "panel" },
            React.createElement("h2", null, "Finance reconciliation & claim review"),
            React.createElement("p", null, "Reconcile source quantities, unit costs and booked amounts. Cash savings, cost avoidance, capacity value and fully loaded intervention costs are separate. Duplicate source-line IDs are rejected."),
            editors.includes(b.user.role) && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "button-row" },
                    React.createElement("select", { "aria-label": "Reviewed trial for benefit ledger", value: chosen ?? '', onChange: (e) => setSelected(e.target.value) },
                        React.createElement("option", { value: "" }, "Choose a reviewed trial"),
                        reviewed.map(r => React.createElement("option", { key: r.id, value: r.id }, r.title))),
                    b.organization.synthetic && React.createElement("button", { className: "button secondary", disabled: !chosen || a.busy, onClick: () => a.run(async () => setInput(JSON.stringify(await api('/benefits/template/' + chosen), null, 2)), false) }, "Load synthetic cost ledger")),
                React.createElement(JsonInput, { label: "Source ledger and reconciliation inputs (JSON)", value: input, onChange: setInput }),
                React.createElement("button", { className: "button", disabled: !input || a.busy, onClick: () => a.run(() => post('/benefits', JSON.parse(input))) }, "Reconcile & submit ledger")),
            React.createElement(Message, { a: a })),
        (records.data ?? []).map(r => React.createElement("section", { className: "panel", key: r.id },
            React.createElement("h3", null, r.title),
            React.createElement("p", null,
                React.createElement("b", null, r.state),
                " \u00B7 ",
                r.result.synthetic ? 'Synthetic financial evidence' : 'Organizational source records',
                " \u00B7 USD"),
            React.createElement("div", { className: "definition-grid" },
                Object.entries(r.result.totals).map(([k, v]) => React.createElement("div", { key: k },
                    React.createElement("span", null, k.replaceAll('_', ' ')),
                    React.createElement("strong", null,
                        "$",
                        String(v)))),
                React.createElement("div", null,
                    React.createElement("span", null, "Reported net cash benefit"),
                    React.createElement("strong", null,
                        "$",
                        r.result.reported_net_cash_benefit_usd)),
                React.createElement("div", null,
                    React.createElement("span", null, "Reported cash ROI"),
                    React.createElement("strong", null,
                        r.result.reported_cash_roi_percent,
                        "%"))),
            React.createElement("p", { className: "inline-note amber" },
                r.result.interpretation,
                " ",
                r.result.synthetic ? 'No actual corporate savings are claimed.' : ''),
            React.createElement("details", null,
                React.createElement("summary", null, "Source lines, calculation and review"),
                React.createElement("pre", null, JSON.stringify({ lines: r.lines, result: r.result, source_sha256: r.source_hash, review_note: r.review_note }, null, 2))),
            r.state === 'submitted' && React.createElement(ReviewButton, { path: `/benefits/${r.id}/review`, record: r, b: b, a: a }))));
}
export function DeploymentStatus() { const s = useStore(), r = useQuery('/deployment/status', s.refreshTick); return React.createElement("section", { className: "panel" },
    React.createElement("h2", null, "Deployment capabilities"),
    r.error ? React.createElement("p", { role: "alert" }, r.error) : React.createElement(React.Fragment, null,
        React.createElement("p", null, "These are runtime configuration facts, not a substitute for a deployment acceptance report."),
        React.createElement("pre", null, JSON.stringify(r.data, null, 2)),
        React.createElement("button", { className: "button secondary", onClick: r.reload }, "Refresh capability status"))); }
//# sourceMappingURL=platform.js.map