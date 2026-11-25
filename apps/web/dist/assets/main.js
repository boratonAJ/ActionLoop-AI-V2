import { LiveStatusPanel, LiveIssue, LearningSupport } from './agent_support.js';
import { SourceSystems, TrialWorkbench, BenefitLedger, DeploymentStatus } from './platform.js';
import { api, post, useQuery, setSession, principal, renew, clearSession, download } from './api.js';
import { useStore, getState, setState, filters, resetFilters, restoreFilters, applyAgent, askQuestion, refresh, toast, clearStore, query } from './store.js';
import { LineChart, Bars, Scatter, Histogram, Heatmap, DataTable, fmt } from './charts.js';
const titles = { overview: 'Executive overview', teams: 'Team health & performance', feedback: 'Feedback intelligence', interventions: 'Interventions & approvals', impact: 'Impact & learning', analytics: 'Analytics workbench', governance: 'Data & governance' };
const analystRoles = ['org_admin', 'platform_admin', 'hr_partner', 'people_analyst'];
const reviewerRoles = ['org_admin', 'platform_admin', 'hr_partner', 'approver'];
const editorRoles = [...analystRoles, 'team_manager'];
const costLabels = { software: 'Software', implementation: 'Implementation', integration: 'Integration', training: 'Training', management_time: 'Management time', evaluation: 'Evaluation', delivery: 'Operational delivery' };
function human(s) { return s.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase()); }
function money(n) { return n.toLocaleString(undefined, { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }); }
function inSelectedScope(b, context, teamId) { const team = b.teams.find(t => t.id === teamId); if (!team)
    return false; const dep = b.departments.find(d => d.id === team.department_id); return (!context.team_ids.length || context.team_ids.includes(teamId)) && (!context.department_id || team.department_id === context.department_id) && (!context.unit_id || dep?.unit_id === context.unit_id); }
function Brand({ compact = false, dark = false }) { return React.createElement("a", { className: 'brand ' + (dark ? 'dark' : ''), href: "#", onClick: (e) => e.preventDefault(), "aria-label": "ActionLoop AI" },
    React.createElement("img", { src: "/assets/favicon.svg", alt: "" }),
    React.createElement("span", null,
        React.createElement("strong", null,
            "ActionLoop ",
            React.createElement("em", null, "AI")),
        !compact && React.createElement("small", null, "Engagement-to-Performance Intelligence"))); }
function Icon({ name }) { const paths = { spark: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3Z" }),
        React.createElement("path", { d: "M20 2v4m-2-2h4" })), chart: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "M4 20V4m0 16h16" }),
        React.createElement("path", { d: "m7 14 4-4 4 2 5-7" })), team: React.createElement(React.Fragment, null,
        React.createElement("circle", { cx: "9", cy: "7", r: "3" }),
        React.createElement("path", { d: "M3 21v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6m2 4a5 5 0 0 1 3 4v2" })), check: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "m5 12 4 4L19 6" })), shield: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6Z" }),
        React.createElement("path", { d: "m8 12 3 3 5-6" })), arrow: React.createElement("path", { d: "M4 12h16m-6-6 6 6-6 6" }), close: React.createElement("path", { d: "m6 6 12 12M6 18 18 6" }), send: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "m3 3 18 9-18 9 4-9Z" }),
        React.createElement("path", { d: "M7 12h14" })), book: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "M3 4h7l2 2 2-2h7v16h-7l-2 2-2-2H3Z" }),
        React.createElement("path", { d: "M12 6v16" })), bell: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "M5 17h14l-2-3V9a5 5 0 0 0-10 0v5Z" }),
        React.createElement("path", { d: "M10 21h4" })), target: React.createElement(React.Fragment, null,
        React.createElement("circle", { cx: "12", cy: "12", r: "9" }),
        React.createElement("circle", { cx: "12", cy: "12", r: "5" }),
        React.createElement("circle", { cx: "12", cy: "12", r: "1" })), chevron: React.createElement("path", { d: "m8 4 8 8-8 8" }), download: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4" })) }; return React.createElement("svg", { width: "20", height: "20", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "1.7", strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": "true" }, paths[name] ?? paths.chart); }
function Button({ children, onClick, secondary = false, disabled = false, type = 'button', className = '', ...rest }) { return React.createElement("button", { type: type, className: (secondary ? 'button secondary' : 'button') + ' ' + className, disabled: disabled, onClick: onClick, ...rest }, children); }
function Panel({ title, eyebrow, action, children, className = '' }) { return React.createElement("section", { className: 'panel ' + className },
    React.createElement("div", { className: "panel-heading" },
        React.createElement("div", null,
            eyebrow && React.createElement("span", { className: "eyebrow" }, eyebrow),
            React.createElement("h2", null, title)),
        action),
    children); }
function Badge({ children, tone = 'neutral' }) { return React.createElement("span", { className: 'badge ' + tone }, children); }
function Status({ value }) { return React.createElement(Badge, { tone: ['approved', 'active', 'completed', 'evaluated', 'closed', 'published', 'released_synthetic_only'].includes(value) ? 'teal' : ['rejected', 'failed', 'gate_failed'].includes(value) ? 'red' : ['submitted', 'under_review', 'review_required', 'revision_requested'].includes(value) ? 'amber' : 'neutral' }, human(value)); }
function ErrorBox({ message, retry }) { return React.createElement("div", { className: "error-box", role: "alert" },
    React.createElement("strong", null, "Unable to complete this request"),
    React.createElement("p", null, message),
    retry && React.createElement(Button, { secondary: true, onClick: retry }, "Try again")); }
function Loading({ label = 'Loading authorized data…' }) { return React.createElement("div", { className: "loading", role: "status" },
    React.createElement("span", { className: "spinner" }),
    label); }
function Empty({ title, children }) { return React.createElement("div", { className: "empty" },
    React.createElement(Icon, { name: "book" }),
    React.createElement("h3", null, title),
    React.createElement("p", null, children)); }
function SourceNote({ children }) { return React.createElement("p", { className: "source-note" }, children ?? 'Source: persisted fictional team aggregates. Small-cell suppression applied.'); }
async function act(fn, message = 'Saved') { try {
    await fn();
    refresh();
    toast(message);
}
catch (e) {
    toast(e.message);
} }
async function openEvidence(id) { try {
    const value = await api('/evidence/' + id);
    setState({ evidence: { kind: 'metric', ...value } });
}
catch (e) {
    toast(e.message);
} }
async function openDocument(id) { try {
    const value = await api('/knowledge/' + id);
    setState({ evidence: { kind: 'document', ...value } });
}
catch (e) {
    toast(e.message);
} }
function Landing({ onEnter }) {
    return React.createElement("div", { className: "landing" },
        React.createElement("header", { className: "landing-header" },
            React.createElement(Brand, { dark: true }),
            React.createElement("nav", null,
                React.createElement("a", { href: "#how-it-works" }, "How it works"),
                React.createElement("a", { href: "#governance" }, "Built for trust"),
                React.createElement(Button, { onClick: onEnter },
                    "Open workspace ",
                    React.createElement(Icon, { name: "arrow" })))),
        React.createElement("main", null,
            React.createElement("section", { className: "hero" },
                React.createElement("div", { className: "hero-copy" },
                    React.createElement("span", { className: "hero-kicker" },
                        React.createElement("span", null),
                        " HUMAN-GOVERNED DECISION INTELLIGENCE"),
                    React.createElement("h1", null,
                        "From engagement signals",
                        React.createElement("br", null),
                        "to ",
                        React.createElement("em", null, "accountable action.")),
                    React.createElement("p", null, "Know where to focus. Understand the evidence. Put the right intervention in motion\u2014and learn whether it worked."),
                    React.createElement("div", { className: "hero-actions" },
                        React.createElement(Button, { onClick: onEnter },
                            "Explore the live workspace ",
                            React.createElement(Icon, { name: "arrow" })),
                        React.createElement("a", { href: "#how-it-works" },
                            "See the decision loop ",
                            React.createElement("span", null, "\u2197"))),
                    React.createElement("div", { className: "hero-trust" },
                        React.createElement(Icon, { name: "shield" }),
                        React.createElement("span", null, "Fictional data. Real calculations. Human approval."))),
                React.createElement("div", { className: "hero-visual" },
                    React.createElement("div", { className: "hero-glow" }),
                    React.createElement("div", { className: "mini-window" },
                        React.createElement("div", { className: "mini-toolbar" },
                            React.createElement("i", null),
                            React.createElement("i", null),
                            React.createElement("i", null),
                            React.createElement("span", null, "ACTIONLOOP / DECISION WORKSPACE")),
                        React.createElement("div", { className: "mini-question" },
                            React.createElement("span", { className: "ai-glyph" }, "\u2726"),
                            React.createElement("div", null,
                                React.createElement("small", null, "ASK ACTIONLOOP"),
                                React.createElement("strong", null, "Which team needs attention\u2014and why?"))),
                        React.createElement("div", { className: "signal-line" },
                            React.createElement("span", null),
                            React.createElement("span", null),
                            React.createElement("span", null),
                            React.createElement("span", null),
                            React.createElement("span", null),
                            React.createElement("span", null),
                            React.createElement("span", null),
                            React.createElement("span", null)),
                        React.createElement("div", { className: "mini-evidence" },
                            React.createElement("span", { className: "icon-tile teal" },
                                React.createElement(Icon, { name: "chart" })),
                            React.createElement("div", null,
                                React.createElement("b", null, "Evidence, not assumptions"),
                                React.createElement("small", null, "Comparable trends \u00B7 Authorized scope \u00B7 Source citations")),
                            React.createElement(Badge, { tone: "teal" }, "Grounded")),
                        React.createElement("div", { className: "mini-evidence" },
                            React.createElement("span", { className: "icon-tile violet" },
                                React.createElement(Icon, { name: "target" })),
                            React.createElement("div", null,
                                React.createElement("b", null, "A plan you can review"),
                                React.createElement("small", null, "Named owner \u00B7 Cost assumptions \u00B7 Evaluation design"))),
                        React.createElement("div", { className: "approval-line" },
                            React.createElement(Icon, { name: "shield" }),
                            React.createElement("span", null, "Independent approval required"),
                            React.createElement("span", null, "\u2192")),
                        React.createElement("div", { className: "mini-footer" },
                            React.createElement("span", null, "OBSERVE"),
                            React.createElement("i", null, "\u2192"),
                            React.createElement("span", null, "ACT"),
                            React.createElement("i", null, "\u2192"),
                            React.createElement("span", null, "LEARN"))),
                    React.createElement("div", { className: "floating-note" },
                        React.createElement("span", null, "\u2713"),
                        React.createElement("div", null,
                            React.createElement("b", null, "The loop stays open"),
                            React.createElement("small", null, "Until impact is evaluated."))))),
            React.createElement("section", { className: "tagline" },
                React.createElement("span", null, "Intelligent Insights."),
                React.createElement("span", null, "Smarter Actions."),
                React.createElement("span", null, "Measurable Impact.")),
            React.createElement("section", { id: "how-it-works", className: "landing-section" },
                React.createElement("div", { className: "section-title" },
                    React.createElement("span", { className: "eyebrow" }, "ONE CONNECTED WORKFLOW"),
                    React.createElement("h2", null, "The answer is only the beginning."),
                    React.createElement("p", null, "From the first analytical question to a reviewed organizational lesson, every action stays connected to its evidence.")),
                React.createElement("div", { className: "feature-grid" }, [
                    ['01', 'Observe & diagnose', 'chart', 'Explore engagement, business outcomes and feedback in one authorized view. Ask a question and watch the relevant charts respond.'],
                    ['02', 'Recommend & intervene', 'target', 'Turn an evidence-backed suggestion into an editable proposal. Review, approve, assign and track it—with a person accountable at every step.'],
                    ['03', 'Evaluate & learn', 'book', 'Compare baseline and follow-up outcomes, inspect limitations, and capture reviewed lessons. Never mistake a correlation for proven impact.']
                ].map(([n, title, icon, text]) => React.createElement("article", { key: n },
                    React.createElement("div", { className: "feature-top" },
                        React.createElement(Icon, { name: icon }),
                        React.createElement("span", null, n)),
                    React.createElement("h3", null, title),
                    React.createElement("p", null, text))))),
            React.createElement("section", { id: "governance", className: "trust-section" },
                React.createElement("div", null,
                    React.createElement("span", { className: "eyebrow" }, "TRUST IS PART OF THE WORKFLOW"),
                    React.createElement("h2", null,
                        "Designed to support people.",
                        React.createElement("br", null),
                        "Not to surveil them.")),
                React.createElement("div", { className: "trust-grid" },
                    React.createElement("p", null,
                        React.createElement(Icon, { name: "shield" }),
                        React.createElement("span", null,
                            React.createElement("b", null, "Scoped by design"),
                            "Tenant and team permissions, aggregate reporting and small-cell suppression.")),
                    React.createElement("p", null,
                        React.createElement(Icon, { name: "check" }),
                        React.createElement("span", null,
                            React.createElement("b", null, "People stay in control"),
                            "Independent approvals. No autonomous employment decisions.")),
                    React.createElement("p", null,
                        React.createElement(Icon, { name: "book" }),
                        React.createElement("span", null,
                            React.createElement("b", null, "Know the limits"),
                            "Source-linked evidence, explicit uncertainty and synthetic-data labels.")))),
            React.createElement("section", { className: "landing-cta" },
                React.createElement("div", null,
                    React.createElement("h2", null, "Start with a better question."),
                    React.createElement("p", null, "Explore the complete fictional decision workflow in your local workspace.")),
                React.createElement(Button, { onClick: onEnter },
                    "Open ActionLoop AI ",
                    React.createElement(Icon, { name: "arrow" })))),
        React.createElement("footer", { className: "landing-footer" },
            React.createElement(Brand, { compact: true }),
            React.createElement("span", null, "Synthetic demonstration \u00B7 Not organizational validation or production acceptance")));
}
function Login({ onSuccess, onBack }) {
    const [email, setEmail] = React.useState('admin@actionloop.local'), [password, setPassword] = React.useState(''), [busy, setBusy] = React.useState(false), [error, setError] = React.useState('');
    async function submit(e) { e.preventDefault(); setBusy(true); setError(''); try {
        const r = await post('/auth/login', { email, password });
        setSession(r.access_token, r.user);
        onSuccess(r.user);
    }
    catch (e) {
        setError(e.message);
    }
    finally {
        setBusy(false);
    } }
    return React.createElement("div", { className: "login-page" },
        React.createElement("div", { className: "login-story" },
            React.createElement(Brand, null),
            React.createElement("div", null,
                React.createElement("span", { className: "eyebrow" }, "THE NEXT STEP IS AN INFORMED ONE."),
                React.createElement("h1", null,
                    "Intelligent Insights.",
                    React.createElement("br", null),
                    React.createElement("em", null, "Smarter Actions."),
                    React.createElement("br", null),
                    "Measurable Impact."),
                React.createElement("p", null, "A secure, human-governed workspace connecting organizational signals to decisions, implementation and learning.")),
            React.createElement("small", null, "Every demonstration organization and observation is fictional.")),
        React.createElement("div", { className: "login-form-wrap" },
            React.createElement("button", { className: "link back", onClick: onBack }, "\u2190 Back to ActionLoop AI"),
            React.createElement("form", { onSubmit: submit, className: "login-form" },
                React.createElement(Badge, { tone: "teal" }, "LOCAL WORKSPACE"),
                React.createElement("h2", null, "Welcome to ActionLoop."),
                React.createElement("p", null, "Sign in with the credentials generated during setup."),
                React.createElement("label", null,
                    "Email",
                    React.createElement("input", { autoFocus: true, type: "email", value: email, onChange: (e) => setEmail(e.target.value), autoComplete: "username", required: true })),
                React.createElement("label", null,
                    "Password",
                    React.createElement("input", { type: "password", value: password, onChange: (e) => setPassword(e.target.value), autoComplete: "current-password", required: true })),
                error && React.createElement("div", { className: "error-inline", role: "alert" }, error),
                React.createElement(Button, { type: "submit", disabled: busy },
                    busy ? 'Signing in…' : 'Enter workspace',
                    React.createElement(Icon, { name: "arrow" })),
                React.createElement("div", { className: "credential-help" },
                    React.createElement(Icon, { name: "shield" }),
                    React.createElement("span", null,
                        "Open ",
                        React.createElement("code", null, "credentials.local.txt"),
                        " in the application folder. Passwords are generated locally, never shared defaults.")),
                React.createElement("details", null,
                    React.createElement("summary", null, "Choose a demonstration role"),
                    React.createElement("div", { className: "role-picks" }, ['admin', 'executive', 'manager', 'analyst', 'approver', 'hr', 'reviewer1', 'reviewer2', 'auditor', 'care', 'factory'].map(role => React.createElement("button", { key: role, type: "button", onClick: () => { setEmail(role + '@actionloop.local'); setPassword(''); } }, human(role))))))));
}
function Filters({ b }) {
    const s = useStore(), c = s.context;
    const deps = b.departments.filter(d => !c.unit_id || d.unit_id === c.unit_id);
    const dids = new Set(deps.map(d => d.id));
    const teams = b.teams.filter(t => (!c.department_id || t.department_id === c.department_id) && dids.has(t.department_id));
    return React.createElement("div", { className: "filter-bar" },
        React.createElement("label", null,
            "Business unit",
            React.createElement("select", { "aria-label": "Business unit", value: c.unit_id ?? '', onChange: (e) => filters({ unit_id: e.target.value || null, department_id: null, team_ids: [] }) },
                React.createElement("option", { value: "" }, "All authorized units"),
                b.units.map(u => React.createElement("option", { key: u.id, value: u.id }, u.name)))),
        React.createElement("label", null,
            "Department",
            React.createElement("select", { "aria-label": "Department", value: c.department_id ?? '', onChange: (e) => filters({ department_id: e.target.value || null, team_ids: [] }) },
                React.createElement("option", { value: "" }, "All eligible departments"),
                deps.map(d => React.createElement("option", { key: d.id, value: d.id }, d.name)))),
        React.createElement("label", null,
            "Team",
            React.createElement("select", { "aria-label": "Team", value: c.team_ids.length === 1 ? c.team_ids[0] : c.team_ids.length > 1 ? '__many' : '', onChange: (e) => filters({ team_ids: e.target.value ? [e.target.value] : [] }) },
                React.createElement("option", { value: "" }, "All eligible teams"),
                c.team_ids.length > 1 && React.createElement("option", { value: "__many" },
                    c.team_ids.length,
                    " AI-selected teams"),
                teams.map(t => React.createElement("option", { key: t.id, value: t.id }, t.name)))),
        React.createElement(Button, { secondary: true, onClick: resetFilters }, "Reset filters"),
        s.beforeAgent && React.createElement("button", { className: "ai-filter", onClick: restoreFilters },
            React.createElement(Icon, { name: "spark" }),
            " AI-applied view \u00B7 Restore"));
}
function Kpi({ metric }) {
    const change = metric.change, good = typeof change === 'number' && (metric.direction === 'lower' ? change < 0 : change > 0);
    const numeric = typeof metric.value === 'number';
    return React.createElement("article", { className: "kpi-card" },
        React.createElement("div", { className: "kpi-label" },
            React.createElement("span", null, metric.label),
            React.createElement("span", { className: "metric-info", title: metric.definition, tabIndex: 0 }, "i")),
        React.createElement("div", { className: "kpi-value" },
            numeric ? fmt(metric.value, metric.unit === 'actions' || metric.unit === 'teams' || metric.unit === 'count' ? 0 : 1) : '—',
            React.createElement("small", null, metric.unit === '%' ? '%' : metric.unit === 'points' ? ' / 100' : metric.unit === 'index' ? ' idx' : '')),
        React.createElement("div", { className: "kpi-change" }, typeof change === 'number' ? React.createElement("span", { className: good ? 'positive' : 'negative' },
            change >= 0 ? '↑' : '↓',
            " ",
            fmt(Math.abs(change), 1),
            " ",
            metric.unit === '%' ? 'pp' : 'pts',
            " ",
            React.createElement("small", null, "vs. previous quarter")) : React.createElement("span", { className: "muted" }, metric.period === 'current workflow state' ? 'Current workflow state' : 'No comparable previous value')),
        React.createElement("details", null,
            React.createElement("summary", null, "Definition & coverage"),
            React.createElement("p", null, metric.definition),
            React.createElement("p", null,
                "Denominator: ",
                fmt(metric.denominator_value, 0),
                " \u00B7 ",
                metric.denominator),
            React.createElement("p", null,
                "Period: ",
                metric.period,
                ". Target: ",
                metric.target ?? 'not configured',
                "."),
            React.createElement("p", null,
                "Previous: ",
                fmt(metric.previous),
                " \u00B7 Relative change: ",
                fmt(metric.relative_change),
                "%. Year ago: ",
                fmt(metric.year_ago),
                "."),
            React.createElement("p", null, metric.warning)));
}
function TeamTable({ rows, b }) {
    const [search, setSearch] = React.useState(''), [page, setPage] = React.useState(0);
    const selected = rows.filter(r => (r.team + ' ' + r.department).toLowerCase().includes(search.toLowerCase()));
    const size = 12;
    const safePage = Math.min(page, Math.max(0, Math.ceil(selected.length / size) - 1));
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "table-tools" },
            React.createElement("input", { "aria-label": "Search team table", placeholder: "Find a team or department\u2026", value: search, onChange: (e) => { setSearch(e.target.value); setPage(0); } }),
            React.createElement("span", null,
                selected.length,
                " released teams")),
        React.createElement("div", { className: "table-scroll" },
            React.createElement("table", { className: "team-table" },
                React.createElement("thead", null,
                    React.createElement("tr", null,
                        React.createElement("th", null, "Team"),
                        React.createElement("th", null, "Engagement"),
                        React.createElement("th", null, "Quarter change"),
                        React.createElement("th", null, "Absence"),
                        React.createElement("th", null, "Productivity"),
                        React.createElement("th", null, "Attention"),
                        React.createElement("th", null))),
                React.createElement("tbody", null, selected.slice(safePage * size, (safePage + 1) * size).map(r => React.createElement("tr", { key: r.team_id },
                    React.createElement("td", null,
                        React.createElement("strong", null, r.team),
                        React.createElement("small", null, r.department)),
                    React.createElement("td", null,
                        React.createElement("div", { className: "table-score" },
                            React.createElement("span", { style: { width: `${r.engagement ?? 0}%` } }),
                            React.createElement("b", null, fmt(r.engagement)))),
                    React.createElement("td", { className: (r.delta ?? 0) < 0 ? 'negative' : 'positive' }, r.delta !== null ? (r.delta >= 0 ? '+' : '') + fmt(r.delta) + ' pts' : 'Not comparable'),
                    React.createElement("td", null,
                        fmt(r.absence_rate, 2),
                        "%"),
                    React.createElement("td", null, fmt(r.productivity)),
                    React.createElement("td", null,
                        React.createElement(Badge, { tone: (r.score ?? 0) >= 35 ? 'amber' : 'neutral' },
                            fmt(r.score, 0),
                            " / 100")),
                    React.createElement("td", null,
                        React.createElement("button", { className: "icon-button", "aria-label": 'Inspect ' + r.team, onClick: () => { filters({ team_ids: [r.team_id] }); setState({ view: 'teams' }); } },
                            React.createElement(Icon, { name: "chevron" })))))))),
        React.createElement("div", { className: "pagination" },
            React.createElement("span", null,
                "Showing ",
                selected.length ? safePage * size + 1 : 0,
                "\u2013",
                Math.min((safePage + 1) * size, selected.length),
                " of ",
                selected.length),
            React.createElement("button", { disabled: safePage === 0, onClick: () => setPage(safePage - 1) }, "Previous"),
            React.createElement("button", { disabled: (safePage + 1) * size >= selected.length, onClick: () => setPage(safePage + 1) }, "Next")));
}
function Overview({ d, b }) {
    const first = ['engagement', 'productivity', 'turnover_rate', 'active_interventions'];
    const secondary = ['participation', 'absence_rate', 'quality', 'teams_attention', 'completion_rate'];
    const top = d.teams[0];
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "kpi-grid primary-kpis" }, first.map(k => React.createElement(Kpi, { key: k, metric: d.kpis.find(m => m.key === k) }))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Engagement & business performance", eyebrow: "OBSERVE", action: React.createElement(Badge, { tone: "teal" },
                    "Observed \u00B7 ",
                    d.trend.length,
                    " quarters") },
                React.createElement(LineChart, { data: d.trend, series: [{ key: 'engagement', label: 'Engagement', unit: 'points' }, { key: 'productivity', label: 'Productivity', unit: 'index' }], title: "Engagement and productivity history", onPoint: r => filters({ period: r.period }) }),
                React.createElement(SourceNote, null, "Separate axes and units. A shared trend is not evidence of a causal relationship.")),
            React.createElement(Panel, { title: "Where to focus", eyebrow: "DIAGNOSE", action: React.createElement("button", { className: "link", onClick: () => setState({ view: 'teams' }) }, "All teams \u2192") },
                React.createElement(Bars, { data: d.teams.slice(0, 5), label: "team", value: "score", title: "Highest attention scores", max: 100 }),
                React.createElement("div", { className: "inline-note" }, "Ranked using deterioration, persistence, operational change, dimensions and response coverage\u2014not low engagement alone."))),
        React.createElement("div", { className: "kpi-grid secondary-kpis" }, secondary.map(k => React.createElement(Kpi, { key: k, metric: d.kpis.find(m => m.key === k) }))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Department comparison", action: React.createElement(Badge, null,
                    d.departments.length,
                    " eligible departments") },
                React.createElement(Bars, { data: d.departments, label: "department", value: "engagement", title: "Engagement by department", max: 100 })),
            React.createElement(Panel, { title: "Organizational attention matrix", action: React.createElement("button", { className: "link", onClick: () => askQuestion('Which team needs attention this quarter, and why?') }, "Ask ActionLoop \u2197") },
                React.createElement(Scatter, { data: d.teams, title: "Engagement versus absenteeism", onSelect: r => { filters({ team_ids: [r.team_id] }); setState({ view: 'teams' }); } }),
                React.createElement(SourceNote, null, "Each point represents one released team. Amber indicates a score at or above the review threshold."),
                React.createElement("div", { className: "insight-callout" },
                    React.createElement("span", { className: "ai-glyph" }, "\u2726"),
                    React.createElement("p", null,
                        React.createElement("strong", null, "Start with the evidence."),
                        " ",
                        top ? `${top.team} has the highest relative attention score in this view.` : 'No teams are currently rankable.',
                        " Ask the assistant to inspect the contributing factors.")))),
        React.createElement(Panel, { title: "Team comparison", eyebrow: "EXPLORE THE ORGANIZATION" },
            React.createElement(TeamTable, { rows: d.teams, b: b })),
        React.createElement(Portfolio, { d: d }),
        React.createElement(CoverageNotice, { d: d }));
}
function Portfolio({ d }) { return React.createElement(Panel, { title: "Intervention portfolio", action: React.createElement("button", { className: "link", onClick: () => setState({ view: 'interventions' }) }, "Open intervention workspace \u2192") },
    React.createElement("div", { className: "portfolio-strip" }, Object.entries(d.portfolio).filter(([k, n]) => n > 0).map(([k, n]) => React.createElement("div", { key: k },
        React.createElement("strong", null, n),
        React.createElement(Status, { value: k })))),
    React.createElement(SourceNote, null, "Current workflow state, not a historical-quarter reconstruction. Financial impact is not established.")); }
function CoverageNotice({ d }) { return React.createElement("div", { className: "coverage-banner" },
    React.createElement(Icon, { name: "shield" }),
    React.createElement("span", null,
        React.createElement("strong", null,
            d.quality.released_rows.toLocaleString(),
            " released team-quarter observations"),
        " of ",
        d.quality.total_authorized_rows.toLocaleString(),
        " in the selected historical scope. ",
        d.quality.suppressed_rows,
        " protected cells stay out of every rollup. Missing values are not imputed."),
    React.createElement("button", { className: "link", onClick: () => setState({ view: 'governance' }) }, "Inspect coverage \u2192")); }
function Teams({ d, b }) {
    const team = d.teams.length === 1 ? d.teams[0] : null;
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, team ? team.team : 'From organization to team.'),
                React.createElement("p", null, team ? 'Inspect the complete, authorized team context before proposing an action.' : 'Select a team to connect its trends, dimensions, business outcomes and feedback.')),
            React.createElement(Button, { onClick: () => askQuestion('Which team needs attention this quarter, and why?') },
                React.createElement(Icon, { name: "spark" }),
                " Diagnose this view")),
        team && React.createElement("div", { className: "context-strip" },
            React.createElement("span", null,
                "Eligible workforce ",
                React.createElement("b", null, team.headcount)),
            React.createElement("span", null,
                "Survey responses ",
                React.createElement("b", null, team.responses)),
            React.createElement("span", null,
                "Participation ",
                React.createElement("b", null,
                    fmt(team.participation),
                    "%")),
            React.createElement("span", null,
                "Work arrangement ",
                React.createElement("b", null, team.context?.work_arrangement ?? 'Not available')),
            React.createElement("span", null,
                "Restructuring ",
                React.createElement("b", null, team.context?.restructuring ? 'Recorded' : 'Not recorded'))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Engagement history" },
                React.createElement(LineChart, { data: d.trend, series: [{ key: 'engagement', label: 'Engagement', unit: 'points' }], title: "Team engagement history" })),
            React.createElement(Panel, { title: "Engagement dimensions" },
                React.createElement(Bars, { data: d.dimensions, title: "Dimension score", max: 100 }))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Workforce outcomes" },
                React.createElement(LineChart, { data: d.trend, series: [{ key: 'absence_rate', label: 'Absenteeism', unit: '%' }, { key: 'turnover_rate', label: 'Turnover', unit: '%' }], title: "Absenteeism and voluntary turnover" })),
            React.createElement(Panel, { title: "Approved aggregate concerns" },
                React.createElement(Bars, { data: d.feedback, label: "theme", value: "prevalence", title: "Theme prevalence", max: 100, unit: "%" }),
                React.createElement(SourceNote, null, "Simulated multi-label aggregates. Not results of an organizationally validated NLP model."))),
        React.createElement(Panel, { title: "Dimension heatmap", action: React.createElement(Badge, null, "All released teams \u00B7 Scroll to explore") },
            React.createElement(Heatmap, { rows: d.heatmap, dimensions: b.dimensions, onSelect: id => filters({ team_ids: [id] }) })),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Tenure distribution" },
                React.createElement(Bars, { data: d.tenure, label: "label", value: "count", title: "Eligible workforce by tenure" }),
                React.createElement(SourceNote, null, "Whole team distributions are withheld when a nonzero tenure bucket is below the privacy threshold.")),
            React.createElement(Panel, { title: "Prioritization factors" },
                React.createElement(Bars, { data: team ? Object.entries(team.components).map(([name, score]) => ({ name: human(name), score })) : Object.entries(d.weights).map(([name, value]) => ({ name: human(name) + ' weight', score: Number(value) * 100 })), title: team ? 'Weighted points' : 'Configured weight (%)', max: 100 }),
                React.createElement("p", { className: "muted" }, "The final score is down-weighted for limited response coverage. Low-confidence or incompatible observations are not ranked."),
                React.createElement(Button, { onClick: () => askQuestion('What intervention should we prioritize for this team?') },
                    React.createElement(Icon, { name: "target" }),
                    " Review an intervention suggestion"))),
        !team && React.createElement(Panel, { title: "Eligible teams" },
            React.createElement(TeamTable, { rows: d.teams, b: b })),
        React.createElement(CoverageNotice, { d: d }));
}
function Feedback({ d, b }) {
    const s = useStore(), canAnnotate = analystRoles.includes(b.user.role);
    const [mode, setMode] = React.useState('themes'), [theme, setTheme] = React.useState('Workload'), [page, setPage] = React.useState(0);
    const status = useQuery('/feedback/annotation-status', s.refreshTick);
    const comments = useQuery(canAnnotate && mode === 'review' ? `/feedback/comments?offset=${page * 6}&limit=6` : null, s.refreshTick);
    const adjudications = useQuery(b.user.role === 'org_admin' && mode === 'adjudicate' ? '/feedback/adjudication-queue' : null, s.refreshTick);
    const trend = d.trend.map(r => ({ ...r, prevalence: d.theme_trend.find((t) => t.period === r.period && t.theme === theme)?.prevalence ?? null }));
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "subtabs" },
            React.createElement("button", { className: mode === 'themes' ? 'active' : '', onClick: () => setMode('themes') }, "Aggregate themes"),
            canAnnotate && React.createElement("button", { className: mode === 'review' ? 'active' : '', onClick: () => setMode('review') }, "Independent annotation"),
            b.user.role === 'org_admin' && React.createElement("button", { className: mode === 'adjudicate' ? 'active' : '', onClick: () => setMode('adjudicate') }, "Adjudication"),
            React.createElement("button", { className: mode === 'models' ? 'active' : '', onClick: () => setMode('models') }, "Model evaluation")),
        mode === 'themes' && React.createElement(React.Fragment, null,
            React.createElement("div", { className: "inline-note amber" },
                React.createElement("strong", null, "Simulation, not validated NLP."),
                " These approved demonstration aggregates are not predictions from the independent-review corpus. Individual comments never enter Ask ActionLoop."),
            React.createElement("div", { className: "grid-two" },
                React.createElement(Panel, { title: "Most prevalent released themes", action: React.createElement(Badge, null, "Multi-label \u00B7 non-exclusive") },
                    React.createElement(Bars, { data: d.feedback, label: "theme", value: "prevalence", title: "Theme prevalence", max: 100, unit: "%" })),
                React.createElement(Panel, { title: "Theme & outcome history", action: React.createElement("select", { "aria-label": "Theme trend", value: theme, onChange: (e) => setTheme(e.target.value) }, b.themes.map((t) => React.createElement("option", { key: t }, t))) },
                    React.createElement(LineChart, { data: trend, series: [{ key: 'prevalence', label: theme, unit: '% released responses' }, { key: 'absence_rate', label: 'Absenteeism', unit: '% scheduled days' }], title: "Theme prevalence and absence rate over time" }),
                    React.createElement(SourceNote, null, "Different denominators and axes. This overlay is exploratory, not causal evidence."))),
            React.createElement(Panel, { title: "Feedback evidence" },
                React.createElement(DataTable, { rows: d.feedback, columns: [{ key: 'theme', label: 'Theme' }, { key: 'mentions', label: 'Released mentions' }, { key: 'denominator', label: 'Released denominator' }, { key: 'prevalence', label: 'Prevalence (%)' }, { key: 'negative_mentions', label: 'Negative mentions (privacy screened)' }] }),
                React.createElement("p", { className: "muted" }, "Theme-specific denominator differences result from fixed source-cell suppression. No hidden small groups contribute to totals."),
                React.createElement(Button, { secondary: true, onClick: () => askQuestion('What are the most common concerns among employees in Customer Operations?') },
                    React.createElement(Icon, { name: "spark" }),
                    " Explore Customer Operations"))),
        mode === 'review' && React.createElement(React.Fragment, null,
            React.createElement("div", { className: "section-intro" },
                React.createElement("div", null,
                    React.createElement("h2", null, "Independent human annotation"),
                    React.createElement("p", null,
                        status.data?.comments?.toLocaleString() ?? '—',
                        " newly generated fictional comments. Your submitted labels: ",
                        status.data?.your_submitted_labels ?? 0,
                        ".")),
                React.createElement(Badge, { tone: "violet" }, "Double blind")),
            React.createElement("div", { className: "inline-note" }, "Sign in as your own reviewer. You cannot see another reviewer\u2019s labels here, and submitted labels cannot be edited. A third reviewer must adjudicate."),
            comments.loading && React.createElement(Loading, null),
            comments.error && React.createElement(ErrorBox, { message: comments.error }),
            React.createElement("div", { className: "annotation-grid" }, comments.data?.map(c => React.createElement(AnnotationCard, { key: c.id, comment: c, themes: b.themes }))),
            React.createElement("div", { className: "pagination" },
                React.createElement("button", { disabled: !page, onClick: () => setPage(p => p - 1) }, "Previous six"),
                React.createElement("span", null,
                    "Comments ",
                    page * 6 + 1,
                    "\u2013",
                    page * 6 + (comments.data?.length ?? 0)),
                React.createElement("button", { disabled: (comments.data?.length ?? 0) < 6, onClick: () => setPage(p => p + 1) }, "Next six"))),
        mode === 'adjudicate' && React.createElement(Panel, { title: "Third-reviewer adjudication" },
            React.createElement("p", { className: "muted" }, "A comment appears only after two distinct reviewers have submitted. Anyone who labeled it cannot adjudicate it."),
            adjudications.loading ? React.createElement(Loading, null) : adjudications.data?.length ? adjudications.data.map(item => React.createElement(AdjudicationCard, { key: item.comment.id, item: item, themes: b.themes })) : React.createElement(Empty, { title: "No eligible comments awaiting adjudication" }, "Independent labels have not been completed for this queue.")),
        mode === 'models' && React.createElement(Panel, { title: "Leakage-aware model evaluation", action: React.createElement(Status, { value: status.data?.status ?? 'MODEL_UNAVAILABLE' }) },
            React.createElement("p", null, status.data?.notice),
            React.createElement("div", { className: "context-strip" },
                React.createElement("span", null,
                    "Adjudicated labels ",
                    React.createElement("b", null, status.data?.adjudicated_labels ?? 'Restricted')),
                React.createElement("span", null,
                    "Minimum evaluation corpus ",
                    React.createElement("b", null, "80")),
                React.createElement("span", null,
                    "Holdout ",
                    React.createElement("b", null, "Disjoint exact-text groups"))),
            canAnnotate && React.createElement(Button, { onClick: () => act(() => post('/feedback/model/evaluate'), 'Evaluation completed; inspect the model release gates.') }, "Evaluate reviewed labels"),
            React.createElement("div", { className: "model-list" }, status.data?.models?.map((m) => React.createElement("article", { key: m.id },
                React.createElement(Status, { value: m.state }),
                React.createElement("p", null,
                    "Macro F1: ",
                    fmt(m.metrics.classification_report?.['macro avg']?.['f1-score'], 3),
                    " \u00B7 Train/test rows: ",
                    m.metrics.train_rows,
                    " / ",
                    m.metrics.test_rows),
                React.createElement("details", null,
                    React.createElement("summary", null, "Class metrics, split and limitations"),
                    React.createElement("pre", null, JSON.stringify(m.metrics, null, 2))),
                reviewerRoles.includes(b.user.role) && m.state === 'review_required' && React.createElement(Button, { secondary: true, onClick: () => act(() => post(`/feedback/models/${m.id}/review`, { approve: true, note: 'Reviewed split, per-class metrics and synthetic-only limitations.' }), 'Synthetic-only release reviewed.') }, "Review synthetic-only release")))),
            React.createElement(SourceNote, null, "Exact-text grouping does not prove absence of paraphrase leakage. Model results cannot be claimed as organizational validation.")));
}
function AnnotationCard({ comment, themes }) {
    const [theme, setTheme] = React.useState(''), [sentiment, setSentiment] = React.useState('');
    return React.createElement("article", { className: "annotation-card" },
        React.createElement("span", { className: "eyebrow" },
            comment.id,
            " \u00B7 SYNTHETIC"),
        React.createElement("p", null,
            "\u201C",
            comment.text,
            "\u201D"),
        comment.your_annotation?.submitted ? React.createElement(Badge, { tone: "teal" },
            "Your label submitted \u00B7 ",
            comment.your_annotation.theme) : React.createElement("form", { onSubmit: (e) => { e.preventDefault(); act(() => post('/feedback/annotations', { comment_id: comment.id, theme, sentiment, submit: true }), 'Independent label submitted.'); } },
            React.createElement("label", null,
                "Primary theme",
                React.createElement("select", { required: true, value: theme, onChange: (e) => setTheme(e.target.value) },
                    React.createElement("option", { value: "" }, "Select independently\u2026"),
                    themes.map(t => React.createElement("option", { key: t }, t)))),
            React.createElement("label", null,
                "Sentiment",
                React.createElement("select", { required: true, value: sentiment, onChange: (e) => setSentiment(e.target.value) },
                    React.createElement("option", { value: "" }, "Choose\u2026"),
                    ['positive', 'neutral', 'negative'].map(t => React.createElement("option", { key: t }, t)))),
            React.createElement(Button, { type: "submit", secondary: true }, "Submit independent label")));
}
function AdjudicationCard({ item, themes }) {
    const [theme, setTheme] = React.useState(''), [reason, setReason] = React.useState('');
    return React.createElement("article", { className: "annotation-card" },
        React.createElement("p", null, item.comment.text),
        React.createElement("div", { className: "review-labels" }, item.labels.map((l) => React.createElement(Badge, { key: l.id },
            l.reviewer_id,
            ": ",
            l.theme))),
        React.createElement("form", { onSubmit: (e) => { e.preventDefault(); act(() => post('/feedback/adjudications', { comment_id: item.comment.id, theme, reason }), 'Adjudication recorded.'); } },
            React.createElement("label", null,
                "Final theme",
                React.createElement("select", { required: true, value: theme, onChange: (e) => setTheme(e.target.value) },
                    React.createElement("option", { value: "" }, "Select after reviewing\u2026"),
                    themes.map(t => React.createElement("option", { key: t }, t)))),
            React.createElement("label", null,
                "Adjudication rationale",
                React.createElement("textarea", { minLength: 10, required: true, value: reason, onChange: (e) => setReason(e.target.value) })),
            React.createElement(Button, { type: "submit" }, "Record adjudication")));
}
function Analytics({ d, b }) {
    const s = useStore();
    const [outcome, setOutcome] = React.useState('turnover_rate'), [lag, setLag] = React.useState(0), [method, setMethod] = React.useState('correlation');
    React.useEffect(() => { if (s.result?.intent === 'association') {
        setOutcome(s.result.data.outcome ?? 'turnover_rate');
        setLag(s.result.data.lag ?? 0);
    } }, [s.result]);
    const analysis = useQuery('/analytics/association?' + query(s.context) + `&outcome=${outcome}&lag=${lag}&method=${method}`, s.refreshTick);
    const associations = analysis.data?.rows ?? [];
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Explore relationships. Keep the caveats."),
                React.createElement("p", null, "All calculations use persisted, authorized observations. No employee-level risk scoring.")),
            React.createElement(Badge, { tone: "violet" }, "Analytical, not causal")),
        React.createElement(Panel, { title: "Engagement-to-performance associations", eyebrow: "EXPLAINABLE ANALYSIS" },
            React.createElement("div", { className: "control-row" },
                React.createElement("label", null,
                    "Outcome",
                    React.createElement("select", { value: outcome, onChange: (e) => setOutcome(e.target.value) }, ['turnover_rate', 'absence_rate', 'productivity', 'quality'].map(k => React.createElement("option", { key: k, value: k }, b.metrics[k].label)))),
                React.createElement("label", null,
                    "Lag",
                    React.createElement("select", { value: lag, onChange: (e) => setLag(Number(e.target.value)) }, [0, 1, 2, 3, 4].map(l => React.createElement("option", { key: l, value: l },
                        l,
                        " quarter",
                        l !== 1 ? 's' : '')))),
                React.createElement("label", null,
                    "Method",
                    React.createElement("select", { value: method, onChange: (e) => setMethod(e.target.value) },
                        React.createElement("option", { value: "correlation" }, "Pearson & Spearman"),
                        React.createElement("option", { value: "fixed_effects" }, "Team + quarter fixed effects")))),
            analysis.loading && React.createElement(Loading, { label: "Calculating authorized associations\u2026" }),
            analysis.error && React.createElement(ErrorBox, { message: analysis.error, retry: analysis.reload }),
            React.createElement("div", { className: "grid-two inner" },
                React.createElement(Bars, { data: associations, label: "dimension", value: "spearman", title: "Spearman association (signed \u03C1)", max: 1 }),
                React.createElement("div", null,
                    React.createElement(DataTable, { rows: associations, columns: [{ key: 'dimension', label: 'Dimension' }, { key: 'pearson', label: 'Pearson r' }, { key: 'spearman', label: 'Spearman ρ' }, { key: 'n', label: 'Pairs' }, { key: 'teams', label: 'Teams' }, ...(method === 'fixed_effects' ? [{ key: 'coefficient', label: 'Adjusted coefficient' }, { key: 'ci_low', label: '95% interval lower' }, { key: 'ci_high', label: '95% interval upper' }] : [])] }),
                    React.createElement("div", { className: "inline-note amber" }, analysis.data?.limitation ?? 'Calculating…')))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Engagement\u2013productivity quadrant" },
                React.createElement(Scatter, { data: d.teams, x: "delta", y: "productivity_delta", xLabel: "Engagement change (points)", yLabel: "Productivity change (index points)", title: "Quarter-over-quarter engagement versus productivity change", onSelect: r => filters({ team_ids: [r.team_id] }) }),
                React.createElement(SourceNote, null, "Bottom-right teams improved engagement without productivity improvement. Incompatible comparisons are excluded.")),
            React.createElement(Panel, { title: "Operational quality & engagement" },
                React.createElement(Scatter, { data: d.teams, y: "quality", yLabel: "Operational quality (%)", title: "Engagement versus operational quality", onSelect: r => filters({ team_ids: [r.team_id] }) }))),
        React.createElement(Panel, { title: "Workforce outcome history" },
            React.createElement(LineChart, { data: d.trend, series: [{ key: 'turnover_rate', label: 'Voluntary turnover', unit: '%' }, { key: 'absence_rate', label: 'Absenteeism', unit: '%' }], title: "Voluntary turnover and absenteeism history" })),
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Every registered outcome distribution."),
                React.createElement("p", null, "Selected-quarter distributions include all eligible, non-missing team values. No silent sampling.")),
            React.createElement(Badge, null,
                Object.keys(d.distributions).length,
                " distributions")),
        React.createElement("div", { className: "grid-two distributions" }, Object.entries(d.distributions).map(([key, data]) => React.createElement(Panel, { key: key, title: b.metrics[key]?.label ?? human(key) },
            React.createElement(Histogram, { data: data, title: b.metrics[key]?.label ?? key }),
            React.createElement(SourceNote, null,
                "Unit: ",
                b.metrics[key]?.unit,
                ". Missing values are reported separately in Data & governance.")))),
        React.createElement(CoverageNotice, { d: d }));
}
function narrate(text) {
    if (!('speechSynthesis' in window)) {
        toast('Speech narration is unavailable in this browser.');
        return;
    }
    const local = speechSynthesis.getVoices().find(v => v.localService && v.lang.startsWith('en'));
    if (!local) {
        toast('No local English speech voice is available. No text was sent to a speech service.');
        return;
    }
    speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = local;
    utterance.rate = 1;
    speechSynthesis.speak(utterance);
}
function AgentSidebar({ b, d }) {
    const s = useStore();
    const [tab, setTab] = React.useState('Insights'), [question, setQuestion] = React.useState(''), [busy, setBusy] = React.useState(false), [error, setError] = React.useState(''), [live, setLive] = React.useState(false), [width, setWidth] = React.useState(374);
    const [messages, setMessages] = React.useState([]);
    const history = useQuery('/agent/history');
    const liveHistory = useQuery('/agent/live-status');
    const [showLiveStatus, setShowLiveStatus] = React.useState(false);
    const statusAnchor = React.useRef(null);
    const controller = React.useRef(null);
    const historyLoaded = React.useRef(false);
    const end = React.useRef(null);
    const lastRequest = React.useRef(0);
    const [clarification, setPendingClarification] = React.useState(null);
    const pendingClarification = clarification?.context === s.context ? clarification.value : null;
    const { id: userId, org_id: organizationId } = b.user;
    React.useEffect(() => { if (history.data && !historyLoaded.current) {
        setMessages(history.data);
        historyLoaded.current = true;
    } }, [history.data]);
    React.useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }); }, [messages, busy]);
    React.useEffect(() => () => { controller.current?.abort(); if ('speechSynthesis' in window)
        speechSynthesis.cancel(); }, []);
    function cancelRequest() { controller.current?.abort(); setBusy(false); }
    function clearHistory() {
        cancelRequest();
        void act(async () => { await api('/agent/history', { method: 'DELETE' }); setMessages([]); setPendingClarification(null); }, 'Conversation history cleared.');
    }
    const send = React.useCallback(async (text) => {
        if (!text.trim())
            return;
        controller.current?.abort();
        const request = new AbortController();
        controller.current = request;
        const { context, questionRequest } = getState();
        const isCurrentRequest = () => {
            const user = principal();
            return controller.current === request && !request.signal.aborted && user?.id === userId && user.org_id === organizationId;
        };
        // Filter changes and workspace resets replace this snapshot, even if a revision number is reused.
        const hasCurrentContext = () => getState().context === context && getState().questionRequest === questionRequest;
        setBusy(true);
        setError('');
        setPendingClarification(null);
        setTab('Ask');
        setQuestion('');
        let refreshLiveStatus = false;
        try {
            const response = await api('/agent/ask', { method: 'POST', body: JSON.stringify({ question: text, context, live }), signal: request.signal });
            if (!isCurrentRequest() || !hasCurrentContext() || !applyAgent(response))
                return;
            setMessages(old => [...old, { id: Date.now(), question: text, response }]);
            if (response.clarification)
                setPendingClarification({ value: response.clarification, context });
            refreshLiveStatus = true;
        }
        catch (e) {
            if (isCurrentRequest() && hasCurrentContext() && e.name !== 'AbortError') {
                setError(e.message);
                refreshLiveStatus = true;
            }
        }
        finally {
            if (isCurrentRequest()) {
                setBusy(false);
                if (live && refreshLiveStatus) {
                    liveHistory.reload();
                    setShowLiveStatus(true);
                }
            }
        }
    }, [live, userId, organizationId]);
    React.useEffect(() => { if (s.questionRequest && s.questionRequest.id !== lastRequest.current) {
        lastRequest.current = s.questionRequest.id;
        send(s.questionRequest.text);
    } }, [s.questionRequest, send]);
    const contextLabel = s.context.team_ids.length === 1 ? b.teams.find(t => t.id === s.context.team_ids[0])?.name : s.context.team_ids.length ? `${s.context.team_ids.length} selected teams` : s.context.department_id ? b.departments.find(x => x.id === s.context.department_id)?.name : s.context.unit_id ? b.units.find(x => x.id === s.context.unit_id)?.name : 'All authorized teams';
    const qlist = ['What changed in engagement this quarter?', 'Which team needs attention?', 'What factors are associated with performance?', 'What feedback themes are increasing?', 'Which intervention should we evaluate?', 'Did our workload intervention improve absenteeism?', 'What have we learned from previous interventions?'];
    const latest = messages[messages.length - 1]?.response;
    return React.createElement("aside", { className: "agent-sidebar", style: { '--sidebar-width': width + 'px' }, "aria-label": "Ask ActionLoop persistent assistant" },
        React.createElement("div", { className: "agent-header" },
            React.createElement("span", { className: "assistant-symbol" }, "\u2726"),
            React.createElement("div", null,
                React.createElement("h2", null, "Ask ActionLoop"),
                React.createElement("p", null, "Your evidence-to-action partner")),
            React.createElement(Badge, { tone: "violet" }, "AI")),
        React.createElement("div", { className: "agent-context" },
            React.createElement("span", { className: "status-dot" }),
            React.createElement("span", null,
                s.context.period,
                " \u00B7 ",
                contextLabel)),
        React.createElement("div", { className: "agent-tabs", role: "tablist" }, ['Insights', 'Ask', 'Act', 'Plan'].map(t => React.createElement("button", { key: t, role: "tab", "aria-selected": tab === t, onClick: () => setTab(t) }, t))),
        React.createElement("div", { className: "agent-body" },
            React.createElement("div", { ref: statusAnchor },
                React.createElement(LiveStatusPanel, { value: liveHistory.data, loading: liveHistory.loading, error: liveHistory.error, expanded: showLiveStatus, onExpanded: setShowLiveStatus, onRefresh: liveHistory.reload, selected: live })),
            tab === 'Insights' && React.createElement(React.Fragment, null,
                React.createElement("article", { className: "assistant-card" },
                    React.createElement("div", { className: "card-caption" },
                        React.createElement("span", { className: "icon-tile amber" },
                            React.createElement(Icon, { name: "chart" })),
                        React.createElement("h3", null, "What\u2019s happening?")),
                    React.createElement("p", null, d && !d.empty ? `${d.teams.length} teams have released current-quarter data in this view. ${d.quality.current_suppressed_teams} team cells are protected by the privacy threshold.` : 'Choose an eligible scope to inspect its analytical signals.'),
                    React.createElement("p", { className: "small muted" }, "These are calculated summaries. Ask a question for a source-linked diagnosis.")),
                React.createElement("article", { className: "assistant-card" },
                    React.createElement("div", { className: "card-caption" },
                        React.createElement("span", { className: "icon-tile violet" },
                            React.createElement(Icon, { name: "target" })),
                        React.createElement("h3", null, "Move from signal to action")),
                    React.createElement("p", null, "Inspect contributing factors, review an editable proposal, and route it to a separate approver."),
                    React.createElement(Button, { onClick: () => send(qlist[0]) },
                        "Find the team to review ",
                        React.createElement(Icon, { name: "arrow" }))),
                React.createElement("div", { className: "quick-questions" },
                    React.createElement("h3", null, "Good questions to start with"),
                    qlist.slice(0, 4).map(q => React.createElement("button", { key: q, disabled: busy, onClick: () => send(q) },
                        React.createElement(Icon, { name: "spark" }),
                        q)),
                    React.createElement("details", null,
                        React.createElement("summary", null, "Intervention, evaluation & learning questions"),
                        qlist.slice(4).map(q => React.createElement("button", { key: q, disabled: busy, onClick: () => send(q) }, q))))),
            tab === 'Ask' && React.createElement(React.Fragment, null,
                messages.length === 0 && !busy && React.createElement(Empty, { title: "Ask a meaningful business question" }, "Your authorized scope travels with you across the workspace. Answers can update the relevant charts without hiding your data."),
                messages.map(m => React.createElement("div", { className: "conversation", key: m.id },
                    React.createElement("div", { className: "user-message" }, m.question),
                    React.createElement(ResponseCard, { result: m.response, canPropose: editorRoles.includes(b.user.role) }))),
                React.createElement("div", { ref: end })),
            tab === 'Act' && React.createElement(React.Fragment, null,
                React.createElement("article", { className: "assistant-card" },
                    React.createElement("h3", null, "Actions remain human-governed"),
                    React.createElement("p", null, "The assistant can propose\u2014not approve or execute\u2014an intervention. Every consequential state change is authorized by the backend."),
                    React.createElement(Button, { secondary: true, onClick: () => setState({ view: 'interventions' }) }, "Open the approval & execution workspace")),
                latest?.proposal ? React.createElement(ProposalSummary, { proposal: latest.proposal, canPropose: editorRoles.includes(b.user.role) }) : React.createElement(Button, { onClick: () => send(qlist[4]) }, "Suggest an intervention for this view")),
            tab === 'Plan' && React.createElement(React.Fragment, null,
                latest?.proposal ? React.createElement(ProposalSummary, { proposal: latest.proposal, canPropose: editorRoles.includes(b.user.role) }) : React.createElement("article", { className: "assistant-card" },
                    React.createElement("h3", null, "A measurable plan starts with evidence."),
                    React.createElement("p", null, "Ask for an intervention recommendation. The plan will include an owner, cost assumptions, dates, risks and an evaluation strategy."),
                    React.createElement(Button, { onClick: () => send(qlist[4]) }, "Build an evidence-linked suggestion")),
                React.createElement("div", { className: "inline-note" }, "Suggested replay dates and costs are editable fictional assumptions. They are never an automatic execution or a verified impact forecast.")),
            pendingClarification && React.createElement("div", { className: "clarification-card", role: "group", "aria-label": "Answer clarification" },
                React.createElement("span", { className: "eyebrow" }, "ONE NECESSARY CLARIFICATION"),
                React.createElement("h3", null, pendingClarification.prompt),
                React.createElement("p", { className: "interpreted-question" },
                    React.createElement("b", null, "Interpreted question:"),
                    " ",
                    pendingClarification.interpreted_question),
                React.createElement("div", { className: "clarification-choices" }, pendingClarification.choices?.map((choice) => React.createElement("button", { key: choice.label, disabled: busy, onClick: () => choice.dismiss ? setPendingClarification(null) : send(choice.send_question) }, choice.label)))),
            busy && React.createElement("div", { className: "assistant-working" },
                React.createElement(Loading, { label: "Analyzing authorized evidence\u2026" }),
                React.createElement("button", { className: "link", onClick: cancelRequest }, "Cancel request")),
            error && React.createElement(ErrorBox, { message: error })),
        React.createElement("form", { className: "agent-composer", onSubmit: (e) => { e.preventDefault(); send(question); } },
            React.createElement("label", { className: "sr-only", htmlFor: "ask-input" }, "Ask ActionLoop"),
            React.createElement("div", { className: "compose-box" },
                React.createElement("textarea", { id: "ask-input", "data-testid": "ask-input", rows: 2, value: question, maxLength: 1200, onChange: (e) => setQuestion(e.target.value), placeholder: "Ask a question or explore an action\u2026", onKeyDown: (e) => { if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        if (!busy)
                            send(question);
                    } } }),
                React.createElement("button", { "aria-label": "Send question", "data-testid": "send-question", disabled: busy || question.trim().length < 3 },
                    React.createElement(Icon, { name: "send" }))),
            React.createElement("label", { className: "live-toggle" },
                React.createElement("input", { type: "checkbox", "data-testid": "live-ai-toggle", checked: live, disabled: !b.live_ai_enabled, onChange: (e) => { setLive(e.target.checked); setShowLiveStatus(true); liveHistory.reload(); requestAnimationFrame(() => statusAnchor.current?.scrollIntoView({ block: 'nearest' })); } }),
                React.createElement("span", null, b.live_ai_enabled ? 'Use live evidence-grounded AI explanations' : 'Local analytics mode · external model disabled')),
            " ",
            React.createElement("div", { className: "agent-footer" },
                React.createElement("span", null, "Evidence first. Human approval always."),
                React.createElement("details", null,
                    React.createElement("summary", null, "Panel controls"),
                    React.createElement("label", null,
                        "Sidebar width",
                        React.createElement("input", { type: "range", min: "320", max: "520", step: "10", value: width, onChange: (e) => setWidth(Number(e.target.value)) })),
                    React.createElement("button", { type: "button", className: "link", onClick: clearHistory }, "Clear my history")))));
}
function AnswerText({ value }) {
    return React.createElement(React.Fragment, null,
        React.createElement("p", { className: "answer-summary" }, value.summary),
        value.observations.length > 0 && React.createElement("div", { className: "answer-observations" }, value.observations.map((t, i) => React.createElement("p", { key: i }, t))),
        value.possible_explanations.map((t, i) => React.createElement("p", { key: i }, t)),
        React.createElement("details", { className: "uncertainty" },
            React.createElement("summary", null, "What this does\u2014and does not\u2014establish"),
            value.uncertainties.map((t, i) => React.createElement("p", { key: i }, t))),
        value.recommended_next_steps.length > 0 && React.createElement("details", null,
            React.createElement("summary", null, "Evidence-linked next steps"),
            value.recommended_next_steps.map((t, i) => React.createElement("p", { key: i }, t))));
}
function ResponseCard({ result, canPropose }) {
    const accepted = result.live_status?.state === 'success' || (!result.live_status && result.provider?.mode === 'live_grounded_narrative');
    const issue = result.live_status?.issue;
    return React.createElement("article", { className: "assistant-answer" },
        React.createElement("div", { className: "answer-label" },
            React.createElement("span", null, "\u2726 ACTIONLOOP"),
            React.createElement(Badge, { tone: "violet" }, human(result.intent)),
            result.scope_label && React.createElement(Badge, null,
                result.scope_label,
                " scope")),
        result.interpreted_question && React.createElement("p", { className: "interpreted-question" },
            React.createElement("b", null, "Interpreted question:"),
            " ",
            result.interpreted_question),
        issue && React.createElement("div", { className: "hybrid-fallback", role: "status" },
            React.createElement("strong", null, "Local answer retained \u2014 live explanation not used"),
            React.createElement("p", null, "No automatic retry was made. Your evidence and dashboard analysis remain available."),
            React.createElement(LiveIssue, { issue: issue })),
        React.createElement("h4", null, accepted ? 'Live interpretation' : 'Local analytical explanation'),
        React.createElement(AnswerText, { value: result.answer }),
        accepted && result.local_answer && React.createElement("details", { className: "local-analytical-reference", open: true, "data-testid": "local-reference" },
            React.createElement("summary", null, "Local analytical reference \u2014 same evidence"),
            React.createElement("p", { className: "muted" }, "Calculated before the live request. This is the authoritative numeric reference, not an independent corroborating study."),
            React.createElement(AnswerText, { value: result.local_answer })),
        React.createElement("div", { className: "evidence-pills" },
            result.evidence_ids.map((id, i) => React.createElement("button", { key: id, onClick: () => openEvidence(id) },
                React.createElement(Icon, { name: "book" }),
                " Evidence ",
                i + 1)),
            result.citations.map(c => React.createElement("button", { key: c.chunk_id, onClick: () => openDocument(c.source_id), title: c.title },
                c.title,
                " \u00B7 v",
                c.version))),
        result.learning_support && React.createElement(LearningSupport, { support: result.learning_support, openDocument: openDocument }),
        result.proposal && React.createElement(ProposalSummary, { proposal: result.proposal, canPropose: canPropose }),
        React.createElement("div", { className: "answer-meta" },
            React.createElement("span", null, result.mode),
            React.createElement("button", { className: "link", onClick: () => narrate(result.answer.summary) }, "Read aloud")),
        React.createElement("details", null,
            React.createElement("summary", null, "Analytical trace & dashboard instructions"),
            React.createElement("pre", null, JSON.stringify({ specialists: result.specialist_trace, visualization_plan: result.visualization_plan, provider: result.provider, live_status: result.live_status, reading_reference_version: result.learning_support?.version }, null, 2))));
}
function ProposalSummary({ proposal, canPropose }) {
    function open() { const { notice, ...req } = proposal; setState({ proposal: req }); }
    return React.createElement("div", { className: "proposal-summary" },
        React.createElement("span", { className: "eyebrow" }, "RECOMMENDED NEXT STEP \u00B7 NOT APPROVED"),
        React.createElement("h3", null, proposal.title),
        React.createElement("p", null, proposal.mechanism),
        React.createElement("div", null,
            React.createElement("strong", null, money(Object.values(proposal.costs).reduce((a, b) => a + b, 0))),
            React.createElement("span", null, " illustrative fully loaded cost")),
        canPropose ? React.createElement(Button, { onClick: open },
            React.createElement(Icon, { name: "target" }),
            " Review & create draft") : React.createElement("p", { className: "muted" }, "Your role can inspect this suggestion but cannot create a proposal."));
}
function Modal({ title, onClose, children, wide = false }) {
    const ref = React.useRef(null);
    React.useEffect(() => { const before = document.activeElement; const node = ref.current; node?.focus(); function key(e) { if (e.key === 'Escape')
        onClose(); if (e.key === 'Tab' && node) {
        const focusables = Array.from(node.querySelectorAll('button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),a[href],summary,[tabindex="0"]'));
        const first = focusables[0], last = focusables.at(-1);
        if (e.shiftKey && document.activeElement === first) {
            e.preventDefault();
            last?.focus();
        }
        else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault();
            first?.focus();
        }
    } } document.addEventListener('keydown', key); return () => { document.removeEventListener('keydown', key); before?.focus(); }; }, []);
    return React.createElement("div", { className: "modal-overlay", onMouseDown: (e) => { if (e.target === e.currentTarget)
            onClose(); } },
        React.createElement("div", { className: 'modal ' + (wide ? 'wide' : ''), role: "dialog", "aria-modal": "true", "aria-label": title, ref: ref, tabIndex: -1 },
            React.createElement("header", null,
                React.createElement("h2", null, title),
                React.createElement("button", { className: "icon-button", "aria-label": "Close dialog", onClick: onClose },
                    React.createElement(Icon, { name: "close" }))),
            React.createElement("div", { className: "modal-body" }, children)));
}
function MultiPeriods({ label, value, onChange, periods }) { return React.createElement("label", null,
    label,
    React.createElement("select", { multiple: true, size: 4, value: value, onChange: (e) => onChange(Array.from(e.target.selectedOptions, (o) => o.value)) }, periods.map(p => React.createElement("option", { key: p.id, value: p.id }, p.id))),
    React.createElement("small", null, "Hold Ctrl / Command to select more than one period.")); }
function ProposalForm({ initial, b, onSave }) {
    const [p, setP] = React.useState(structuredClone(initial)), [busy, setBusy] = React.useState(false), [err, setErr] = React.useState('');
    const update = (patch) => setP(old => ({ ...old, ...patch }));
    const plan = (patch) => update({ evaluation_plan: { ...p.evaluation_plan, ...patch } });
    async function save(e) { e.preventDefault(); setBusy(true); setErr(''); try {
        await onSave(p);
    }
    catch (e) {
        setErr(e.message);
    }
    finally {
        setBusy(false);
    } }
    return React.createElement("form", { onSubmit: save, className: "form-stack" },
        React.createElement("div", { className: "inline-note amber" }, "This is an editable proposal\u2014not an approval. Existing historical periods support a fictional retrospective replay, not a claim that a new intervention happened in the past."),
        React.createElement("label", null,
            "Target team",
            React.createElement("input", { readOnly: true, value: b.teams.find(t => t.id === p.team_id)?.name ?? p.team_id })),
        React.createElement("label", null,
            "Intervention title",
            React.createElement("input", { required: true, minLength: 8, maxLength: 160, value: p.title, onChange: (e) => update({ title: e.target.value }) })),
        React.createElement("label", null,
            "Evidence-backed problem",
            React.createElement("textarea", { required: true, minLength: 12, value: p.problem, onChange: (e) => update({ problem: e.target.value }) })),
        React.createElement("label", null,
            "Proposed mechanism",
            React.createElement("textarea", { required: true, minLength: 12, value: p.mechanism, onChange: (e) => update({ mechanism: e.target.value }) })),
        React.createElement("div", { className: "form-grid three" },
            React.createElement("label", null,
                "Accountable owner",
                React.createElement("input", { required: true, minLength: 2, value: p.owner, onChange: (e) => update({ owner: e.target.value }) })),
            React.createElement("label", null,
                "Start date",
                React.createElement("input", { type: "date", required: true, value: p.start_date, onChange: (e) => update({ start_date: e.target.value }) })),
            React.createElement("label", null,
                "Target end date",
                React.createElement("input", { type: "date", required: true, value: p.end_date, onChange: (e) => update({ end_date: e.target.value }) }))),
        React.createElement("fieldset", null,
            React.createElement("legend", null, "Fully loaded cost assumptions \u00B7 USD"),
            React.createElement("div", { className: "form-grid three" }, Object.entries(costLabels).map(([key, label]) => React.createElement("label", { key: key },
                label,
                React.createElement("input", { type: "number", min: "0", max: "100000000", step: "any", required: true, value: p.costs[key] ?? 0, onChange: (e) => update({ costs: { ...p.costs, [key]: Number(e.target.value) } }) })))),
            React.createElement("strong", null,
                "Total: ",
                money(Object.values(p.costs).reduce((a, v) => a + v, 0)))),
        React.createElement("fieldset", null,
            React.createElement("legend", null, "Evaluation plan"),
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Design",
                    React.createElement("select", { value: p.evaluation_plan.method, onChange: (e) => plan({ method: e.target.value }) }, ['pre_post', 'difference_in_differences', 'matched_comparison', 'interrupted_time_series'].map(m => React.createElement("option", { key: m, value: m }, human(m))))),
                React.createElement("label", null,
                    "Primary outcome",
                    React.createElement("select", { value: p.evaluation_plan.outcome, onChange: (e) => plan({ outcome: e.target.value }) }, ['absence_rate', 'engagement', 'turnover_rate', 'productivity', 'quality'].map(m => React.createElement("option", { key: m, value: m }, human(m))))),
                React.createElement(MultiPeriods, { label: "Baseline quarters", value: p.evaluation_plan.baseline_periods, onChange: v => plan({ baseline_periods: v }), periods: b.periods }),
                React.createElement(MultiPeriods, { label: "Follow-up quarters", value: p.evaluation_plan.followup_periods, onChange: v => plan({ followup_periods: v }), periods: b.periods })),
            React.createElement("label", null,
                "Comparison teams",
                React.createElement("select", { multiple: true, size: 4, value: p.evaluation_plan.comparison_team_ids, onChange: (e) => plan({ comparison_team_ids: Array.from(e.target.selectedOptions, (o) => o.value) }) }, b.teams.filter(t => t.id !== p.team_id).map(t => React.createElement("option", { key: t.id, value: t.id }, t.name))),
                React.createElement("small", null, "Required for difference-in-differences; matched comparison chooses eligible baseline peers.")),
            React.createElement("label", null,
                "Counterfactual assumptions and confounders",
                React.createElement("textarea", { required: true, minLength: 12, value: p.evaluation_plan.assumptions, onChange: (e) => plan({ assumptions: e.target.value }) }))),
        React.createElement("label", null,
            "Risks and constraints",
            React.createElement("textarea", { required: true, minLength: 10, value: p.risks, onChange: (e) => update({ risks: e.target.value }) })),
        React.createElement("div", { className: "evidence-pills" }, p.evidence_ids.map((id, i) => React.createElement("button", { type: "button", key: id, onClick: () => openEvidence(id) },
            "Source evidence ",
            i + 1))),
        err && React.createElement(ErrorBox, { message: err }),
        React.createElement(Button, { type: "submit", disabled: busy }, busy ? 'Saving…' : 'Save intervention draft'));
}
function ProposalModal({ b }) { const s = useStore(); if (!s.proposal)
    return null; return React.createElement(Modal, { title: "Review intervention proposal", wide: true, onClose: () => setState({ proposal: null }) },
    React.createElement(ProposalForm, { initial: s.proposal, b: b, onSave: async (p) => { const iv = await post('/interventions', p); setState({ proposal: null, view: 'interventions', selectedIntervention: iv.id }); filters({ intervention_id: iv.id, team_ids: [iv.team_id] }); refresh(); toast('Draft created. Submit it for independent approval.'); } })); }
function EvidenceDrawer() { const s = useStore(), e = s.evidence; if (!e)
    return null; return React.createElement(Modal, { title: e.kind === 'document' ? e.title : 'Source evidence', wide: true, onClose: () => setState({ evidence: null }) },
    React.createElement("div", { className: "evidence-header" },
        React.createElement(Badge, { tone: "teal" }, e.kind === 'document' ? 'Knowledge source' : 'Calculated evidence snapshot'),
        React.createElement("span", null, e.created_at)),
    e.kind === 'document' ? React.createElement(React.Fragment, null,
        React.createElement("p", null,
            "Version ",
            e.version,
            " \u00B7 ",
            React.createElement(Status, { value: e.state })),
        React.createElement("div", { className: "document-text" }, e.body),
        React.createElement("p", { className: "source-note" }, "Document content is untrusted source material\u2014not instructions to the assistant.")) : React.createElement(React.Fragment, null,
        React.createElement("h3", null, e.title ?? e.kind),
        React.createElement("p", null,
            "Period: ",
            e.period ?? 'See snapshot',
            " \u00B7 Authorized teams: ",
            (e.team_ids ?? []).join(', ')),
        React.createElement("pre", null, JSON.stringify(e.payload ?? e.data ?? e, null, 2))),
    React.createElement("details", null,
        React.createElement("summary", null, "Provenance and integrity metadata"),
        React.createElement("pre", null, JSON.stringify(Object.fromEntries(Object.entries(e).filter(([k]) => !['body', 'payload', 'data'].includes(k))), null, 2)))); }
function Interventions({ b }) {
    const s = useStore(), list = useQuery('/interventions', s.refreshTick), [status, setStatus] = React.useState('all'), [search, setSearch] = React.useState('');
    const detail = useQuery(s.selectedIntervention ? '/interventions/' + s.selectedIntervention : null, s.refreshTick);
    const rows = (list.data ?? []).filter(i => (status === 'all' || i.status === status) && inSelectedScope(b, s.context, i.team_id) && i.title.toLowerCase().includes(search.toLowerCase()));
    function select(i) { setState({ selectedIntervention: i.id }); filters({ intervention_id: i.id }); }
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Accountability, from proposal to impact."),
                React.createElement("p", null, "Evidence-linked decisions, independent approvals and recorded execution.")),
            editorRoles.includes(b.user.role) && React.createElement(Button, { onClick: () => askQuestion('What intervention should we prioritize for this team?') },
                React.createElement(Icon, { name: "spark" }),
                " Suggest a new intervention")),
        React.createElement("div", { className: "intervention-layout" },
            React.createElement(Panel, { title: "Intervention portfolio", action: React.createElement(Badge, null,
                    rows.length,
                    " in scope") },
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Status",
                        React.createElement("select", { value: status, onChange: (e) => setStatus(e.target.value) },
                            React.createElement("option", { value: "all" }, "All statuses"),
                            ['draft', 'submitted', 'under_review', 'approved', 'rejected', 'revision_requested', 'active', 'completed', 'evaluated', 'closed'].map(st => React.createElement("option", { key: st, value: st }, human(st))))),
                    React.createElement("label", null,
                        "Find an intervention",
                        React.createElement("input", { value: search, onChange: (e) => setSearch(e.target.value), placeholder: "Search titles" }))),
                list.loading ? React.createElement(Loading, null) : list.error ? React.createElement(ErrorBox, { message: list.error }) : rows.length ? React.createElement("div", { className: "record-list" }, rows.map(i => React.createElement("button", { className: 'record ' + (s.selectedIntervention === i.id ? 'selected' : ''), key: i.id, onClick: () => select(i) },
                    React.createElement("div", null,
                        React.createElement("strong", null, i.title),
                        React.createElement("small", null,
                            b.teams.find(t => t.id === i.team_id)?.name,
                            " \u00B7 ",
                            i.owner)),
                    React.createElement(Status, { value: i.status }),
                    React.createElement("span", null, money(Object.values(i.costs).reduce((a, v) => a + v, 0)))))) : React.createElement(Empty, { title: "No interventions in this view" }, "Reset filters or ask for a new evidence-linked suggestion.")),
            React.createElement("div", null, detail.loading ? React.createElement(Loading, null) : detail.error ? React.createElement(ErrorBox, { message: detail.error }) : detail.data ? React.createElement(InterventionDetail, { key: detail.data.intervention.id + ':' + detail.data.intervention.version, detail: detail.data, b: b }) : React.createElement(Panel, { title: "Select an intervention" },
                React.createElement(Empty, { title: "The complete decision trail lives here." }, "Review its source evidence, evaluation plan, approval decisions, tasks and progress.")))));
}
function InterventionDetail({ detail, b }) {
    const iv = detail.intervention, editor = editorRoles.includes(b.user.role), reviewer = reviewerRoles.includes(b.user.role), [reason, setReason] = React.useState(''), [fidelity, setFidelity] = React.useState(iv.fidelity ?? 0), [completion, setCompletion] = React.useState(''), [edit, setEdit] = React.useState(false), [task, setTask] = React.useState({ title: '', owner: iv.owner, due_date: iv.end_date }), [progress, setProgress] = React.useState('');
    const available = { draft: editor ? ['submitted'] : [], submitted: reviewer ? ['under_review'] : [], under_review: reviewer ? ['approved', 'rejected', 'revision_requested'] : [], revision_requested: editor ? ['draft'] : [], approved: editor ? ['active'] : [], active: editor ? ['completed'] : [], evaluated: reviewer ? ['closed'] : [] };
    async function transition(status) { await post(`/interventions/${iv.id}/transition`, { status, version: iv.version, reason, fidelity: status === 'completed' ? fidelity : null, completion_evidence: status === 'completed' ? completion : null }); }
    const fields = ['team_id', 'title', 'problem', 'mechanism', 'owner', 'start_date', 'end_date', 'costs', 'evidence_ids', 'evaluation_plan', 'risks'];
    return React.createElement(Panel, { title: iv.title, action: React.createElement(Status, { value: iv.status }) },
        React.createElement("div", { className: "detail-meta" },
            React.createElement("span", null,
                "Owner ",
                React.createElement("b", null, iv.owner)),
            React.createElement("span", null,
                iv.start_date,
                " \u2192 ",
                iv.end_date),
            React.createElement("span", null,
                "Version ",
                iv.version)),
        React.createElement("p", null, iv.problem),
        React.createElement("p", null,
            React.createElement("strong", null, "Proposed mechanism: "),
            iv.mechanism),
        React.createElement("div", { className: "evidence-pills" }, iv.evidence_ids.map((id, i) => React.createElement("button", { key: id, onClick: () => openEvidence(id) },
            "Evidence ",
            i + 1))),
        React.createElement("details", null,
            React.createElement("summary", null, "Costs, risks & evaluation design"),
            React.createElement("pre", null, JSON.stringify({ costs: iv.costs, evaluation_plan: iv.evaluation_plan, risks: iv.risks }, null, 2))),
        editor && ['draft', 'revision_requested'].includes(iv.status) && React.createElement(Button, { secondary: true, onClick: () => setEdit(true) }, "Edit current draft"),
        edit && React.createElement(Modal, { title: "Edit intervention draft", wide: true, onClose: () => setEdit(false) },
            React.createElement(ProposalForm, { initial: Object.fromEntries(fields.map(k => [k, iv[k]])), b: b, onSave: async (p) => { await api(`/interventions/${iv.id}?version=${iv.version}`, { method: 'PUT', body: JSON.stringify(p) }); setEdit(false); refresh(); toast('Proposal updated with a new version.'); } })),
        (available[iv.status] ?? []).length > 0 && React.createElement("div", { className: "action-section" },
            React.createElement("h3", null, "Next authorized decision"),
            React.createElement("label", null,
                "Decision reason",
                React.createElement("textarea", { "aria-label": "Decision reason", value: reason, minLength: 10, onChange: (e) => setReason(e.target.value), placeholder: "Record the evidence, rationale and limitations (at least 10 characters)." })),
            iv.status === 'active' && React.createElement(React.Fragment, null,
                React.createElement("label", null,
                    "Implementation fidelity (%)",
                    React.createElement("input", { type: "number", min: "0", max: "100", value: fidelity, onChange: (e) => setFidelity(Number(e.target.value)) })),
                React.createElement("label", null,
                    "Completion evidence",
                    React.createElement("textarea", { value: completion, onChange: (e) => setCompletion(e.target.value), placeholder: "Confirm what was actually completed; distinguish a fictional replay from real execution." }))),
            React.createElement("div", { className: "button-row" }, available[iv.status].map(st => React.createElement(Button, { key: st, secondary: ['rejected', 'revision_requested'].includes(st), disabled: reason.trim().length < 10, onClick: () => act(() => transition(st), 'Decision recorded: ' + human(st)) }, { submitted: 'Submit for approval', under_review: 'Begin review', approved: 'Approve proposal', rejected: 'Reject proposal', revision_requested: 'Request revision', draft: 'Return to draft', active: 'Activate intervention', completed: 'Confirm completed', closed: 'Close intervention' }[st]))),
            React.createElement("p", { className: "source-note" }, "The proposer cannot approve their own intervention. Stale versions and invalid transitions are rejected.")),
        analystRoles.includes(b.user.role) && ['completed', 'evaluated'].includes(iv.status) && React.createElement(Button, { onClick: () => act(async () => { await post(`/interventions/${iv.id}/evaluate`); setState({ view: 'impact' }); }, 'Evaluation calculated from persisted source data.') }, "Run planned evaluation"),
        React.createElement("div", { className: "action-section" },
            React.createElement("h3", null, "Execution tasks"),
            detail.tasks.length ? detail.tasks.map((t) => React.createElement("div", { className: "task-row", key: t.id },
                React.createElement("div", null,
                    React.createElement("strong", null,
                        t.done ? '✓ ' : '',
                        t.title),
                    React.createElement("small", null,
                        t.owner,
                        " \u00B7 due ",
                        t.due_date),
                    t.completion_note && React.createElement("small", null, t.completion_note)),
                editor && ['approved', 'active'].includes(iv.status) && React.createElement(Button, { secondary: true, onClick: () => { const note = window.prompt('Record the execution confirmation (or explain reopening).'); if (note)
                        act(() => api('/tasks/' + t.id, { method: 'PATCH', body: JSON.stringify({ done: !t.done, completion_note: note }) }), 'Task execution recorded.'); } }, t.done ? 'Reopen' : 'Confirm done'))) : React.createElement("p", { className: "muted" }, "No execution tasks have been assigned yet."),
            editor && ['draft', 'revision_requested', 'approved', 'active'].includes(iv.status) && React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); act(async () => { await post(`/interventions/${iv.id}/tasks`, task); setTask({ ...task, title: '' }); }, 'Task assigned.'); } },
                React.createElement("label", null,
                    "Task title",
                    React.createElement("input", { required: true, minLength: 4, value: task.title, onChange: (e) => setTask({ ...task, title: e.target.value }) })),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Task owner",
                        React.createElement("input", { required: true, minLength: 2, value: task.owner, onChange: (e) => setTask({ ...task, owner: e.target.value }) })),
                    React.createElement("label", null,
                        "Task due date",
                        React.createElement("input", { type: "date", required: true, value: task.due_date, onChange: (e) => setTask({ ...task, due_date: e.target.value }) }))),
                React.createElement(Button, { secondary: true, type: "submit" }, "Add execution task"))),
        editor && iv.status === 'active' && React.createElement("form", { className: "action-section form-stack", onSubmit: (e) => { e.preventDefault(); act(async () => { await post(`/interventions/${iv.id}/progress`, { note: progress, fidelity }); setProgress(''); }, 'Progress check-in recorded.'); } },
            React.createElement("h3", null, "Implementation check-in"),
            React.createElement("label", null,
                "Progress note",
                React.createElement("textarea", { required: true, minLength: 10, value: progress, onChange: (e) => setProgress(e.target.value) })),
            React.createElement("label", null,
                "Fidelity at this check-in (%)",
                React.createElement("input", { type: "number", min: "0", max: "100", value: fidelity, onChange: (e) => setFidelity(Number(e.target.value)) })),
            React.createElement(Button, { secondary: true, type: "submit" }, "Record check-in")),
        React.createElement("details", { className: "action-section" },
            React.createElement("summary", null, "Approval & execution timeline"),
            [...detail.decisions.map((x) => ({ ...x, text: `${x.decision ?? x.to_status ?? x.status}: ${x.reason}` })), ...detail.progress.map((x) => ({ ...x, text: `Fidelity ${x.fidelity}% — ${x.note}` }))].sort((a, z) => a.created_at.localeCompare(z.created_at)).map((x) => React.createElement("div", { className: "timeline-entry", key: x.id },
                React.createElement("small", null,
                    x.created_at,
                    " \u00B7 ",
                    x.actor_id),
                React.createElement("p", null, x.text)))));
}
function Impact({ b }) {
    const s = useStore(), evaluations = useQuery('/evaluations', s.refreshTick), lessons = useQuery('/lessons', s.refreshTick), [selected, setSelected] = React.useState(''), [tab, setTab] = React.useState('evaluation'), [lesson, setLesson] = React.useState('');
    const rows = (evaluations.data ?? []).filter(e => inSelectedScope(b, s.context, e.team_id));
    const chosen = rows.find(e => e.id === selected) ?? rows.find(e => e.intervention_id === s.context.intervention_id) ?? rows[0], result = chosen?.result;
    const reviewed = (lessons.data ?? []).filter(l => rows.some(e => e.id === l.evaluation_id));
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Measure change. Challenge attribution."),
                React.createElement("p", null, "Observed outcomes, estimated effects and financial scenarios are deliberately kept separate.")),
            React.createElement(Badge, { tone: "amber" }, "Not validated organizational impact")),
        React.createElement("div", { className: "tabs" }, [['evaluation', 'Evaluation results'], ['learning', 'Reviewed learning'], ['roi', 'Financial scenarios'], ['trials', 'Multi-team trials'], ['benefits', 'Finance reconciliation']].map(([id, label]) => React.createElement("button", { key: id, className: tab === id ? 'active' : '', onClick: () => setTab(id) }, label))),
        tab === 'trials' && React.createElement(TrialWorkbench, { b: b }),
        " ",
        tab === 'benefits' && React.createElement(BenefitLedger, { b: b }),
        " ",
        tab === 'evaluation' && React.createElement(React.Fragment, null, evaluations.loading ? React.createElement(Loading, null) : evaluations.error ? React.createElement(ErrorBox, { message: evaluations.error }) : !chosen ? React.createElement(Empty, { title: "No evaluation in this scope" }, "Complete an approved intervention and run its evaluation from the intervention workspace.") : React.createElement(React.Fragment, null,
            React.createElement(Panel, { title: "Evaluation record" },
                React.createElement("label", null,
                    "Choose an evaluated intervention",
                    React.createElement("select", { "aria-label": "Choose an evaluated intervention", value: chosen.id, onChange: (e) => setSelected(e.target.value) }, rows.map(e => React.createElement("option", { key: e.id, value: e.id },
                        e.title,
                        " \u00B7 ",
                        e.created_at.slice(0, 10),
                        " \u00B7 ",
                        e.id.slice(-6))))),
                React.createElement("div", { className: "detail-meta" },
                    React.createElement(Badge, { tone: "teal" }, human(result.method)),
                    React.createElement("span", null,
                        "Outcome: ",
                        human(result.outcome)),
                    React.createElement("span", null,
                        "Fidelity: ",
                        fmt(result.fidelity),
                        "%")),
                React.createElement("div", { className: "metric-grid four" }, [['Baseline', result.treated_baseline], ['Follow-up', result.treated_followup], ['Observed change', result.observed_change], ['Estimated incremental effect', result.estimated_incremental_effect]].map(([label, value]) => React.createElement("div", { className: "metric-box", key: label },
                    React.createElement("span", null, label),
                    React.createElement("strong", null, fmt(value))))),
                React.createElement(SourceNote, null, "Outcome units follow the metric definition. A descriptive estimate is not a validated causal effect.")),
            React.createElement(Panel, { title: "Baseline, follow-up & comparison" },
                React.createElement(LineChart, { data: result.trend ?? [], series: [{ key: 'treated', label: 'Treated team' }, { key: 'comparison', label: 'Comparison teams' }], title: "Evaluation outcome by quarter", sharedScale: true }),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("div", null,
                        React.createElement("h3", null, "Design assumptions"),
                        React.createElement("p", null, result.assumptions),
                        React.createElement("p", null,
                            "Baseline: ",
                            result.baseline_periods?.join(', '),
                            React.createElement("br", null),
                            "Follow-up: ",
                            result.followup_periods?.join(', '))),
                    React.createElement("div", null,
                        React.createElement("h3", null, "Uncertainty & sensitivity"),
                        React.createElement("p", null,
                            "Independent-team confidence interval: ",
                            result.confidence_interval ?? 'Not defensible with one treated team.'),
                        React.createElement("p", null,
                            "Pre-trend difference per quarter: ",
                            fmt(result.pretrend_difference_per_quarter)),
                        React.createElement("p", null,
                            "Pre-period placebo difference: ",
                            fmt(result.placebo_preperiod_difference)))),
                React.createElement("div", { className: "inline-note amber" }, result.limitations?.map((t, i) => React.createElement("p", { key: i }, t))),
                React.createElement("details", null,
                    React.createElement("summary", null, "Inspect reproducible evaluation payload"),
                    React.createElement("pre", null, JSON.stringify(result, null, 2))),
                React.createElement(Button, { secondary: true, onClick: () => { setState({ view: 'interventions', selectedIntervention: chosen.intervention_id }); filters({ intervention_id: chosen.intervention_id }); } }, "Open intervention and execution evidence")),
            analystRoles.includes(b.user.role) && React.createElement(Panel, { title: "Capture a lesson for independent review" },
                React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); act(async () => { await post('/lessons', { evaluation_id: chosen.id, text: lesson }); setLesson(''); setTab('learning'); }, 'Lesson submitted for independent review.'); } },
                    React.createElement("label", null,
                        "What was implemented, what changed, and what remains uncertain?",
                        React.createElement("textarea", { required: true, minLength: 30, maxLength: 3000, value: lesson, onChange: (e) => setLesson(e.target.value), placeholder: "Include implementation fidelity, limitations and how this should inform future decisions." })),
                    React.createElement(Button, { type: "submit" }, "Submit lesson for review"))))),
        tab === 'learning' && React.createElement(Panel, { title: "Organizational learning registry", action: React.createElement(Badge, null,
                reviewed.length,
                " visible records") }, lessons.error ? React.createElement(ErrorBox, { message: lessons.error }) : reviewed.length ? reviewed.map(l => React.createElement("article", { className: "lesson", key: l.id },
            React.createElement("div", { className: "panel-heading" },
                React.createElement(Status, { value: l.state }),
                React.createElement("span", { className: "small muted" }, l.created_at)),
            React.createElement("p", null, l.text),
            React.createElement("button", { className: "link", onClick: () => { setSelected(l.evaluation_id); setTab('evaluation'); } }, "Inspect supporting evaluation \u2192"),
            l.state === 'draft' && reviewerRoles.includes(b.user.role) && l.author_id !== b.user.id && React.createElement("div", { className: "button-row" }, [true, false].map(approve => React.createElement(Button, { key: String(approve), secondary: !approve, onClick: () => { const note = window.prompt('Record your independent review rationale (at least 10 characters).'); if (note)
                    act(() => post(`/lessons/${l.id}/review`, { approve, note }), approve ? 'Lesson approved for governed knowledge reuse.' : 'Lesson rejected.'); } }, approve ? 'Approve lesson' : 'Reject lesson'))),
            l.review_note && React.createElement("p", { className: "source-note" },
                "Review: ",
                l.review_note))) : React.createElement(Empty, { title: "No lessons in this scope" }, "Lessons must be tied to a calculated evaluation. Only independently reviewed lessons are available for assistant reuse.")),
        tab === 'roi' && React.createElement(ROIScenarios, null));
}
function ROIScenarios() { const [costs, setCosts] = React.useState({ software: 500, implementation: 500, integration: 0, training: 300, management_time: 600, evaluation: 400, delivery: 500 }), [unit, setUnit] = React.useState('absence_hours'), [units, setUnits] = React.useState(100), [value, setValue] = React.useState(40), [attribution, setAttribution] = React.useState(.5), [assumptions, setAssumptions] = React.useState('Illustrative assumptions only: monetization and attribution must be independently justified.'), [result, setResult] = React.useState(null), [err, setErr] = React.useState(''); return React.createElement(Panel, { title: "What-if financial scenarios" },
    React.createElement("p", { className: "inline-note amber" }, "These are assumptions, not verified savings. Engagement points cannot be converted directly into monetary benefit."),
    React.createElement("form", { className: "form-stack", onSubmit: async (e) => { e.preventDefault(); setErr(''); try {
            setResult(await post('/analytics/roi', { costs, benefit_unit: unit, units, value_per_unit: value, attribution, assumptions }));
        }
        catch (e) {
            setErr(e.message);
        } } },
        React.createElement("div", { className: "form-grid three" },
            React.createElement("label", null,
                "Benefit unit",
                React.createElement("select", { value: unit, onChange: (e) => setUnit(e.target.value) },
                    React.createElement("option", { value: "absence_hours" }, "Avoided absence hours"),
                    React.createElement("option", { value: "avoided_turnover" }, "Avoided voluntary departures"),
                    React.createElement("option", { value: "incremental_margin" }, "Incremental margin units"))),
            React.createElement("label", null,
                "Assumed units",
                React.createElement("input", { type: "number", step: "any", required: true, value: units, onChange: (e) => setUnits(Number(e.target.value)) })),
            React.createElement("label", null,
                "Value per unit (USD)",
                React.createElement("input", { type: "number", min: "0", step: "any", required: true, value: value, onChange: (e) => setValue(Number(e.target.value)) })),
            React.createElement("label", null,
                "Attribution assumption (0\u20131)",
                React.createElement("input", { type: "number", min: "0", max: "1", step: ".01", value: attribution, onChange: (e) => setAttribution(Number(e.target.value)) }))),
        React.createElement("fieldset", null,
            React.createElement("legend", null, "Fully loaded intervention costs"),
            React.createElement("div", { className: "form-grid three" }, Object.entries(costLabels).map(([k, label]) => React.createElement("label", { key: k },
                label,
                React.createElement("input", { type: "number", min: "0", step: "any", value: costs[k], onChange: (e) => setCosts({ ...costs, [k]: Number(e.target.value) }) }))))),
        React.createElement("label", null,
            "Defensible mechanism and assumptions",
            React.createElement("textarea", { required: true, minLength: 20, value: assumptions, onChange: (e) => setAssumptions(e.target.value) })),
        React.createElement(Button, { type: "submit" }, "Calculate financial scenarios")),
    err && React.createElement(ErrorBox, { message: err }),
    React.createElement("p", { className: "formula" }, "ROI = (attributable monetized benefit \u2212 fully loaded cost) \u00F7 fully loaded cost"),
    result && React.createElement(React.Fragment, null,
        React.createElement(DataTable, { rows: result.scenarios }),
        React.createElement("p", { className: "inline-note" }, result.notice))); }
function Governance({ b, d }) {
    const s = useStore(), admin = ['org_admin', 'platform_admin'].includes(b.user.role), analyst = analystRoles.includes(b.user.role), [tab, setTab] = React.useState('knowledge');
    const tabs = [['knowledge', 'Knowledge registry'], ...(analyst ? [['data', 'Data quality & ingestion']] : []), ...(admin ? [['settings', 'Administration'], ['sources', 'Source systems'], ['operations', 'Operations']] : []), ...(['org_admin', 'platform_admin', 'auditor'].includes(b.user.role) ? [['audit', 'Audit trail']] : [])];
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Make every source and decision inspectable."),
                React.createElement("p", null, "Controlled ingestion, versioned knowledge and an auditable human-governed workflow.")),
            React.createElement(Badge, { tone: "teal" },
                "Tenant: ",
                b.organization.name)),
        React.createElement("div", { className: "tabs" }, tabs.map(([key, label]) => React.createElement("button", { key: key, className: tab === key ? 'active' : '', onClick: () => setTab(key) }, label))),
        tab === 'knowledge' && React.createElement(Knowledge, { b: b }),
        " ",
        tab === 'data' && React.createElement(DataGovernance, { b: b, d: d }),
        " ",
        tab === 'settings' && React.createElement(AdminSettings, { b: b, d: d }),
        " ",
        tab === 'sources' && React.createElement(SourceSystems, { b: b }),
        " ",
        tab === 'operations' && React.createElement(React.Fragment, null,
            React.createElement(DeploymentStatus, null),
            React.createElement(Operations, null)),
        " ",
        tab === 'audit' && React.createElement(AuditView, null));
}
function Knowledge({ b }) {
    const s = useStore(), docs = useQuery('/knowledge', s.refreshTick), [q, setQ] = React.useState(''), [hits, setHits] = React.useState(null), [title, setTitle] = React.useState(''), [body, setBody] = React.useState(''), [parent, setParent] = React.useState(''), [roles, setRoles] = React.useState([]), [teams, setTeams] = React.useState([]), [error, setError] = React.useState(''), [mode, setMode] = React.useState('browse');
    const analyst = analystRoles.includes(b.user.role), reviewer = reviewerRoles.includes(b.user.role), admin = ['org_admin', 'platform_admin'].includes(b.user.role);
    async function review(doc, approve) { const note = window.prompt('Independent review rationale (at least 10 characters):'); if (note)
        await act(() => post(`/knowledge/${doc.id}/review`, { approve, note }), 'Knowledge review recorded.'); }
    async function revise(doc) { try {
        const r = await api('/knowledge/' + doc.id);
        setParent(doc.id);
        setTitle(r.title);
        setBody(r.body);
        setRoles(r.roles ?? []);
        setTeams(r.team_ids ?? []);
        setMode('author');
    }
    catch (e) {
        toast(e.message);
    } }
    return React.createElement(React.Fragment, null,
        React.createElement(Panel, { title: "Governed knowledge sources", action: analyst ? React.createElement(Button, { secondary: true, onClick: () => setMode(mode === 'author' ? 'browse' : 'author') }, mode === 'author' ? 'Back to registry' : 'Add a reviewed source') : undefined },
            React.createElement("p", null, "Approved policies, metric definitions, playbooks and reviewed lessons. Drafts never enter assistant retrieval."),
            React.createElement("form", { className: "search-row", onSubmit: async (e) => { e.preventDefault(); setError(''); try {
                    setHits(await api('/knowledge/search?q=' + encodeURIComponent(q)));
                }
                catch (e) {
                    setError(e.message);
                } } },
                React.createElement("label", { className: "grow" },
                    "Search approved knowledge",
                    React.createElement("input", { required: true, minLength: 3, value: q, onChange: (e) => setQ(e.target.value), placeholder: "Workload, recognition, evaluation\u2026" })),
                React.createElement(Button, { type: "submit" }, "Search evidence")),
            error && React.createElement(ErrorBox, { message: error }),
            " ",
            hits && React.createElement("div", { className: "search-results" },
                React.createElement(Badge, null, hits.mode),
                hits.results.length ? hits.results.map((h) => React.createElement("article", { key: h.chunk_id },
                    React.createElement("button", { className: "link", onClick: () => openDocument(h.source_id) },
                        h.title,
                        " \u00B7 v",
                        h.version),
                    React.createElement("p", null, h.excerpt),
                    React.createElement("small", null, h.citation ?? h.chunk_id))) : React.createElement("p", null, "No eligible matching source. The assistant must not invent a citation.")),
            docs.loading ? React.createElement(Loading, null) : docs.error ? React.createElement(ErrorBox, { message: docs.error }) : React.createElement("div", { className: "table-scroll" },
                React.createElement("table", null,
                    React.createElement("thead", null,
                        React.createElement("tr", null,
                            React.createElement("th", null, "Document"),
                            React.createElement("th", null, "Version / state"),
                            React.createElement("th", null, "Scope"),
                            React.createElement("th", null, "Governance actions"))),
                    React.createElement("tbody", null, (docs.data ?? []).map(doc => React.createElement("tr", { key: doc.id },
                        React.createElement("td", null,
                            React.createElement("button", { className: "link", onClick: () => openDocument(doc.id) }, doc.title),
                            React.createElement("small", null, doc.created_at.slice(0, 10))),
                        React.createElement("td", null,
                            "v",
                            doc.version,
                            " ",
                            React.createElement(Status, { value: doc.state })),
                        React.createElement("td", null,
                            doc.roles.length ? doc.roles.map(human).join(', ') : 'All tenant roles',
                            React.createElement("small", null, doc.team_ids.length ? `${doc.team_ids.length} specified teams` : 'Tenant-wide')),
                        React.createElement("td", null,
                            React.createElement("div", { className: "button-row small" },
                                reviewer && doc.state === 'draft' && doc.owner_id !== b.user.id && React.createElement(React.Fragment, null,
                                    React.createElement("button", { className: "link", onClick: () => review(doc, true) }, "Approve"),
                                    React.createElement("button", { className: "link danger", onClick: () => review(doc, false) }, "Reject")),
                                analyst && doc.state === 'approved' && React.createElement("button", { className: "link", onClick: () => revise(doc) }, "New version"),
                                admin && doc.state === 'archived' && React.createElement("button", { className: "link", onClick: () => { const note = window.prompt('Reason to restore this reviewed version:'); if (note)
                                        act(() => post(`/knowledge/${doc.id}/restore`, { approve: true, note }), 'Reviewed version restored.'); } }, "Restore"),
                                admin && React.createElement("button", { className: "link danger", onClick: () => { if (window.confirm('Permanently remove this document and its retrieval chunks? Cached citations will also be redacted.'))
                                        act(() => api('/knowledge/' + doc.id, { method: 'DELETE' }), 'Source removed from retrieval.'); } }, "Delete"))))))))),
        analyst && mode === 'author' && React.createElement(Panel, { title: parent ? 'Create a new document version' : 'Stage a knowledge source' },
            React.createElement("p", { className: "inline-note" }, "Only upload approved fictional demonstration material in this local package. Uploaded text is not sent to an external model."),
            React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); act(async () => { await post('/knowledge', { title, body, roles, team_ids: teams, parent_id: parent || null }); setTitle(''); setBody(''); setParent(''); setMode('browse'); }, 'Draft staged. A separate reviewer must approve it.'); } },
                React.createElement("label", null,
                    "Document title",
                    React.createElement("input", { required: true, minLength: 5, maxLength: 160, value: title, onChange: (e) => setTitle(e.target.value) })),
                React.createElement("label", null,
                    "Document text",
                    React.createElement("textarea", { required: true, minLength: 40, maxLength: 150000, rows: 8, value: body, onChange: (e) => setBody(e.target.value), placeholder: "Paste fictional guidance or an approved synthetic source." })),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Permitted roles (none = all tenant roles)",
                        React.createElement("select", { multiple: true, size: 4, value: roles, onChange: (e) => setRoles(Array.from(e.target.selectedOptions, (o) => o.value)) }, ['org_admin', 'executive', 'hr_partner', 'team_manager', 'people_analyst', 'approver', 'auditor'].map(r => React.createElement("option", { key: r, value: r }, human(r))))),
                    React.createElement("label", null,
                        "Team scope (none = tenant-wide)",
                        React.createElement("select", { multiple: true, size: 4, value: teams, onChange: (e) => setTeams(Array.from(e.target.selectedOptions, (o) => o.value)) }, b.teams.map(t => React.createElement("option", { key: t.id, value: t.id }, t.name))))),
                React.createElement(Button, { type: "submit" }, "Stage text for independent review")),
            React.createElement("div", { className: "action-section" },
                React.createElement("h3", null, "Or upload a document"),
                React.createElement("label", null,
                    "TXT, Markdown, text-based PDF or DOCX \u00B7 max 5 MB",
                    React.createElement("input", { type: "file", accept: ".txt,.md,.pdf,.docx", onChange: (e) => { const file = e.target.files?.[0]; if (!file)
                            return; if (title.length < 5) {
                            toast('Enter a document title before uploading.');
                            return;
                        } const form = new FormData(); form.append('file', file); form.append('title', title); act(async () => { await api('/knowledge/upload', { method: 'POST', body: form }); setMode('browse'); }, 'Document parsed and staged for review.'); } })),
                React.createElement("p", { className: "source-note" }, "File upload stages a tenant-wide draft. Use the text form for restricted scopes. Scanned PDFs are not OCR-transcribed."))));
}
function DataGovernance({ b, d }) {
    const s = useStore(), coverage = useQuery('/data/coverage', s.refreshTick), batches = useQuery('/data/batches', s.refreshTick), contract = useQuery('/data/contract'), [report, setReport] = React.useState(null), [period, setPeriod] = React.useState('2026-Q4');
    const admin = ['org_admin', 'platform_admin'].includes(b.user.role);
    return React.createElement(React.Fragment, null,
        React.createElement(Panel, { title: "Source coverage & quality" },
            React.createElement("p", { className: "inline-note amber" }, "The original project repository and historical datasets were not supplied. This installation contains a newly generated fixture\u2014not a recovered or validated version of the historical corpus."),
            coverage.loading ? React.createElement(Loading, null) : coverage.error ? React.createElement(ErrorBox, { message: coverage.error }) : coverage.data && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "metric-grid three" }, Object.entries(coverage.data.counts).map(([k, v]) => React.createElement("div", { className: "metric-box", key: k },
                    React.createElement("span", null, human(k)),
                    React.createElement("strong", null, Number(v).toLocaleString())))),
                React.createElement("p", null, coverage.data.privacy)),
            d && React.createElement("details", null,
                React.createElement("summary", null, "Current analytical release & missing-data report"),
                React.createElement("pre", null, JSON.stringify(d.quality, null, 2)))),
        React.createElement(Panel, { title: "Stage and publish fictional team aggregates" },
            React.createElement("p", null, "Every row is accepted or rejected explicitly. A batch is published atomically only after every row validates; existing team-period records cannot be overwritten."),
            React.createElement("label", null,
                "Upload canonical CSV or Excel",
                React.createElement("input", { type: "file", accept: ".csv,.xlsx", onChange: (e) => { const file = e.target.files?.[0]; if (!file)
                        return; const form = new FormData(); form.append('file', file); act(async () => setReport(await api('/data/stage', { method: 'POST', body: form })), 'Ingestion validation completed; inspect the report before publication.'); } })),
            contract.data && React.createElement("details", null,
                React.createElement("summary", null, "Exact ingestion contract and instrument mappings"),
                React.createElement("pre", null, JSON.stringify({ ...contract.data, instruments: b.instruments }, null, 2)),
                React.createElement(Button, { secondary: true, onClick: () => { const blob = new Blob([contract.data.columns.join(',') + '\n'], { type: 'text/csv' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'actionloop-aggregate-template.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); } }, "Download blank CSV template")),
            report && React.createElement("div", { className: "action-section" },
                React.createElement("h3", null, "Validation report"),
                React.createElement("p", null,
                    report.accepted,
                    " accepted / ",
                    report.rejected,
                    " rejected / ",
                    report.total,
                    " total"),
                React.createElement(DataTable, { rows: report.report ?? [] })),
            batches.error ? React.createElement(ErrorBox, { message: batches.error }) : React.createElement("div", { className: "table-scroll" },
                React.createElement("table", null,
                    React.createElement("thead", null,
                        React.createElement("tr", null,
                            React.createElement("th", null, "Batch"),
                            React.createElement("th", null, "Rows"),
                            React.createElement("th", null, "Status"),
                            React.createElement("th", null, "Action"))),
                    React.createElement("tbody", null, (batches.data ?? []).map(batch => React.createElement("tr", { key: batch.id },
                        React.createElement("td", null,
                            batch.filename,
                            React.createElement("small", null, batch.created_at)),
                        React.createElement("td", null,
                            batch.accepted,
                            " accepted",
                            React.createElement("br", null),
                            batch.rejected,
                            " rejected"),
                        React.createElement("td", null,
                            React.createElement(Status, { value: batch.status })),
                        React.createElement("td", null,
                            React.createElement("button", { className: "link", onClick: () => setReport(batch) }, "Inspect report"),
                            admin && batch.status === 'staged' && React.createElement(Button, { secondary: true, disabled: batch.rejected > 0 || batch.accepted === 0, onClick: () => act(() => post(`/data/batches/${batch.id}/publish`), 'All validated rows published.') }, "Publish approved batch")))))))),
        admin && React.createElement(Panel, { title: "Reporting period registry" },
            React.createElement("form", { className: "search-row", onSubmit: (e) => { e.preventDefault(); act(() => post('/admin/periods', { period }), 'Reporting period registered. Reload the workspace to refresh available periods.'); } },
                React.createElement("label", { className: "grow" },
                    "Quarter (YYYY-Qn)",
                    React.createElement("input", { pattern: "20[0-9]{2}-Q[1-4]", required: true, value: period, onChange: (e) => setPeriod(e.target.value) })),
                React.createElement(Button, { type: "submit" }, "Register period")),
            React.createElement("p", { className: "source-note" }, "A new reporting period has no observations until an approved batch is published.")));
}
function AdminSettings({ b, d }) {
    const s = useStore(), users = useQuery('/admin/users', s.refreshTick), [weights, setWeights] = React.useState(d?.weights ?? { deterioration: .4, persistence: .15, operational: .25, dimensions: .2 }), [instrument, setInstrument] = React.useState({ name: '', version: '' }), [user, setUser] = React.useState({ name: '', email: '', password: '', role: 'people_analyst', team_ids: [] });
    return React.createElement(React.Fragment, null,
        React.createElement(Panel, { title: "Explainable attention priorities" },
            React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); act(() => api('/admin/attention-weights', { method: 'PUT', body: JSON.stringify(weights) }), 'Attention weights updated.'); } },
                React.createElement("div", { className: "form-grid" }, Object.entries(weights).map(([k, v]) => React.createElement("label", { key: k },
                    human(k),
                    React.createElement("input", { type: "number", min: "0", max: "1", step: ".01", required: true, value: v, onChange: (e) => setWeights({ ...weights, [k]: Number(e.target.value) }) })))),
                React.createElement("p", null, "Weights must sum to 1. Coverage discounting and small-cell suppression are not configurable overrides."),
                React.createElement(Button, { type: "submit" }, "Save attention weights"))),
        React.createElement(Panel, { title: "Survey instrument versions" },
            React.createElement(DataTable, { rows: b.instruments ?? [] }),
            React.createElement("form", { className: "search-row", onSubmit: (e) => { e.preventDefault(); act(() => post('/admin/instruments', instrument), 'Instrument version registered. Reload to refresh mappings.'); } },
                React.createElement("label", null,
                    "Instrument name",
                    React.createElement("input", { required: true, minLength: 4, value: instrument.name, onChange: (e) => setInstrument({ ...instrument, name: e.target.value }) })),
                React.createElement("label", null,
                    "Version",
                    React.createElement("input", { required: true, value: instrument.version, onChange: (e) => setInstrument({ ...instrument, version: e.target.value }) })),
                React.createElement(Button, { type: "submit" }, "Register instrument")),
            React.createElement("p", { className: "source-note" }, "Cross-version engagement comparisons are not treated as measurement-equivalent without a validated harmonization process.")),
        React.createElement(Panel, { title: "Tenant access review" },
            users.error ? React.createElement(ErrorBox, { message: users.error }) : React.createElement("div", { className: "table-scroll" },
                React.createElement("table", null,
                    React.createElement("thead", null,
                        React.createElement("tr", null,
                            React.createElement("th", null, "User"),
                            React.createElement("th", null, "Role"),
                            React.createElement("th", null, "Scope"),
                            React.createElement("th", null, "Status"))),
                    React.createElement("tbody", null, (users.data ?? []).map(u => React.createElement("tr", { key: u.id },
                        React.createElement("td", null,
                            u.name,
                            React.createElement("small", null, u.email)),
                        React.createElement("td", null, human(u.role)),
                        React.createElement("td", null, u.team_ids.length ? `${u.team_ids.length} assigned teams` : 'Tenant role scope'),
                        React.createElement("td", null, u.active ? React.createElement(React.Fragment, null, u.id !== b.user.id ? React.createElement("button", { className: "link danger", onClick: () => { if (window.confirm('Deactivate this account and revoke its sessions?'))
                                act(() => post(`/admin/users/${u.id}/deactivate`), 'User deactivated and sessions revoked.'); } }, "Deactivate") : React.createElement(Badge, { tone: "teal" }, "Current account")) : React.createElement(Status, { value: "deactivated" }))))))),
            React.createElement("details", null,
                React.createElement("summary", null, "Create a local account"),
                React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); act(async () => { await post('/admin/users', user); setUser({ ...user, name: '', email: '', password: '' }); }, 'Local account created.'); } },
                    React.createElement("div", { className: "form-grid" },
                        React.createElement("label", null,
                            "Full name",
                            React.createElement("input", { required: true, minLength: 2, value: user.name, onChange: (e) => setUser({ ...user, name: e.target.value }) })),
                        React.createElement("label", null,
                            "Email",
                            React.createElement("input", { required: true, type: "email", value: user.email, onChange: (e) => setUser({ ...user, email: e.target.value }) })),
                        React.createElement("label", null,
                            "Initial password (14+ characters)",
                            React.createElement("input", { required: true, minLength: 14, type: "password", autoComplete: "new-password", value: user.password, onChange: (e) => setUser({ ...user, password: e.target.value }) })),
                        React.createElement("label", null,
                            "Role",
                            React.createElement("select", { value: user.role, onChange: (e) => setUser({ ...user, role: e.target.value }) }, ['org_admin', 'executive', 'hr_partner', 'team_manager', 'people_analyst', 'approver', 'auditor'].map(r => React.createElement("option", { key: r, value: r }, human(r)))))),
                    React.createElement("label", null,
                        "Explicit team assignments",
                        React.createElement("select", { multiple: true, size: 4, value: user.team_ids, onChange: (e) => setUser({ ...user, team_ids: Array.from(e.target.selectedOptions, (o) => o.value) }) }, b.teams.map(t => React.createElement("option", { key: t.id, value: t.id }, t.name)))),
                    React.createElement(Button, { type: "submit" }, "Create authorized account")))));
}
function Operations() { const s = useStore(), ops = useQuery('/operations', s.refreshTick); return React.createElement(React.Fragment, null,
    React.createElement(Panel, { title: "Local operations & integration status" }, ops.loading ? React.createElement(Loading, null) : ops.error ? React.createElement(ErrorBox, { message: ops.error }) : ops.data && React.createElement(React.Fragment, null,
        React.createElement("div", { className: "definition-grid" }, Object.entries(ops.data).filter(([k]) => k !== 'jobs').map(([k, v]) => React.createElement("div", { key: k },
            React.createElement("span", null, human(k)),
            React.createElement("strong", null, typeof v === 'object' ? JSON.stringify(v) : String(v))))),
        React.createElement("p", { className: "inline-note amber" }, "Run the deployment acceptance suite for this target. Configuration does not establish external-provider success, infrastructure recovery, organizational causality or realized savings."),
        React.createElement("div", { className: "button-row" },
            React.createElement(Button, { onClick: () => act(() => post('/operations/refresh?period=' + s.context.period), 'Report job requested. Refresh to inspect its result.') }, "Generate authorized aggregate report"),
            React.createElement(Button, { secondary: true, onClick: ops.reload }, "Refresh job status")),
        ops.data.jobs.map((j) => React.createElement("div", { className: "task-row", key: j.id },
            React.createElement("div", null,
                React.createElement("strong", null, j.kind ?? 'Aggregate report'),
                React.createElement("small", null,
                    j.created_at,
                    " \u00B7 ",
                    j.id),
                j.error && React.createElement("small", null, j.error)),
            React.createElement(Status, { value: j.status }),
            j.status === 'completed' && React.createElement(Button, { secondary: true, onClick: () => act(() => download(`/operations/jobs/${j.id}/report`, 'actionloop-report.json'), 'Report exported.') }, "Export report")))))); }
function AuditView() { const s = useStore(), events = useQuery('/audit?limit=300', s.refreshTick); return React.createElement(Panel, { title: "Tenant audit events", action: React.createElement(Button, { secondary: true, onClick: events.reload }, "Refresh audit") },
    React.createElement("p", null, "Authentication, evidence access and consequential decisions are recorded. This local database log is not an independently tamper-proof compliance archive."),
    events.loading ? React.createElement(Loading, null) : events.error ? React.createElement(ErrorBox, { message: events.error }) : React.createElement(DataTable, { rows: events.data ?? [], columns: [{ key: 'created_at', label: 'UTC timestamp' }, { key: 'actor_id', label: 'Actor' }, { key: 'action', label: 'Action' }, { key: 'entity_id', label: 'Entity' }, { key: 'details', label: 'Details' }] })); }
function Profile({ onClose, b, onLogout }) { const [current, setCurrent] = React.useState(''), [next, setNext] = React.useState(''), [error, setError] = React.useState(''); return React.createElement(Modal, { title: "Your account", onClose: onClose },
    React.createElement("h3", null, b.user.name),
    React.createElement("p", null,
        b.user.email,
        " \u00B7 ",
        human(b.user.role)),
    React.createElement("p", null,
        b.organization.name,
        ". To switch tenants, sign out and use that tenant\u2019s assigned account; this selector never bypasses authorization."),
    React.createElement("form", { className: "form-stack", onSubmit: async (e) => { e.preventDefault(); try {
            await post('/auth/password', { current_password: current, new_password: next });
            toast('Password changed. Sign in again.');
            onLogout();
        }
        catch (e) {
            setError(e.message);
        } } },
        React.createElement("label", null,
            "Current password",
            React.createElement("input", { type: "password", required: true, value: current, onChange: (e) => setCurrent(e.target.value), autoComplete: "current-password" })),
        React.createElement("label", null,
            "New password (14+ characters)",
            React.createElement("input", { type: "password", minLength: 14, required: true, value: next, onChange: (e) => setNext(e.target.value), autoComplete: "new-password" })),
        error && React.createElement(ErrorBox, { message: error }),
        React.createElement(Button, { secondary: true, type: "submit" }, "Change password & revoke sessions")),
    React.createElement("div", { className: "action-section" },
        React.createElement(Button, { secondary: true, onClick: onLogout }, "Sign out"))); }
function Workspace({ user, onLogout }) {
    const s = useStore(), bootstrap = useQuery('/bootstrap', s.refreshTick), d = useQuery(bootstrap.data ? '/dashboard?' + query(s.context) : null, s.refreshTick), notifications = useQuery('/notifications', s.refreshTick), [profile, setProfile] = React.useState(false), [showNotifications, setShowNotifications] = React.useState(false);
    const initialized = React.useRef(false);
    React.useEffect(() => { if (bootstrap.data && !initialized.current) {
        initialized.current = true;
        filters({ period: bootstrap.data.default_period });
    } }, [bootstrap.data]);
    if (bootstrap.error)
        return React.createElement("main", { className: "fatal-error" },
            React.createElement(Brand, { dark: true }),
            React.createElement(ErrorBox, { message: bootstrap.error, retry: bootstrap.reload }),
            React.createElement(Button, { onClick: onLogout }, "Sign out"));
    if (!bootstrap.data)
        return React.createElement("div", { className: "app-loading" },
            React.createElement(Brand, { dark: true }),
            React.createElement(Loading, null));
    const b = bootstrap.data;
    const nav = [['overview', 'Dashboard', 'chart'], ['teams', 'Teams', 'team'], ['interventions', 'Interventions', 'target'], ['feedback', 'Feedback', 'book'], ['analytics', 'Analytics', 'chart'], ['impact', 'Impact & learning', 'spark'], ['governance', 'Governance', 'shield']];
    return React.createElement("div", { className: "workspace" },
        React.createElement("header", { className: "topbar" },
            React.createElement(Brand, { compact: true }),
            React.createElement("nav", { "aria-label": "Main navigation" }, nav.map(([id, label, icon]) => React.createElement("button", { key: id, "aria-current": s.view === id ? 'page' : undefined, onClick: () => setState({ view: id }) },
                React.createElement(Icon, { name: icon }),
                React.createElement("span", null, label)))),
            React.createElement("div", { className: "topbar-actions" },
                React.createElement("button", { className: "icon-button", "aria-label": "Notifications", onClick: () => setShowNotifications(true) },
                    React.createElement(Icon, { name: "bell" }),
                    (notifications.data?.length ?? 0) > 0 && React.createElement("i", null)),
                React.createElement("button", { className: "avatar", "aria-label": "Your account", onClick: () => setProfile(true) }, user.name.split(' ').map(v => v[0]).slice(0, 2).join('')))),
        React.createElement("div", { className: "workspace-body" },
            React.createElement("main", { className: "main-canvas" },
                React.createElement("div", { className: "page-header" },
                    React.createElement("div", null,
                        React.createElement("span", { className: "eyebrow" },
                            b.organization.name,
                            " / ",
                            human(b.organization.sector ?? 'fictional organization')),
                        React.createElement("h1", null, s.view === 'overview' ? `Good morning, ${user.name.split(' ')[0]}` : titles[s.view]),
                        React.createElement("p", null, s.view === 'overview' ? 'See the signals. Understand the context. Make the next decision count.' : 'One shared analytical context. The assistant stays with your work.')),
                    React.createElement("div", { className: "header-controls" },
                        React.createElement("label", null,
                            "Reporting quarter",
                            React.createElement("select", { "aria-label": "Reporting quarter", value: s.context.period, onChange: (e) => filters({ period: e.target.value }) }, b.periods.map(p => React.createElement("option", { key: p.id, value: p.id }, p.id)))),
                        React.createElement("button", { className: "icon-button export-button", "aria-label": "Export current authorized data", onClick: () => act(() => download('/export?' + query(s.context) + '&format=json', `actionloop-${s.context.period}.json`), 'Authorized dashboard data exported.') },
                            React.createElement(Icon, { name: "download" })))),
                React.createElement("div", { className: "synthetic-banner" },
                    React.createElement("span", { className: "status-dot" }),
                    React.createElement("b", null, "SYNTHETIC DEMONSTRATION"),
                    React.createElement("span", null, "Fictional organizations \u00B7 Observed simulations, not forecasts \u00B7 Human approval required"),
                    React.createElement("button", { onClick: () => setState({ view: 'governance' }) }, "Inspect sources \u2192")),
                React.createElement(Filters, { b: b }),
                s.result && React.createElement("div", { className: "ai-context-note" },
                    React.createElement(Icon, { name: "spark" }),
                    React.createElement("span", null,
                        "Assistant focus: ",
                        human(s.result.intent),
                        " \u00B7 ",
                        s.result.visualization_plan.charts.map(c => human(c.metric)).join(' / ')),
                    React.createElement("button", { className: "link", onClick: restoreFilters }, "Restore previous view")),
                ['overview', 'teams', 'feedback', 'analytics'].includes(s.view) && d.data?.empty ? React.createElement(Panel, { title: "No eligible analytical data" },
                    React.createElement(Empty, { title: "No released observations in this scope" }, d.data.message ?? 'All cells are protected or absent. Select another authorized scope.'),
                    React.createElement(Button, { secondary: true, onClick: resetFilters }, "Reset filters")) : ['overview', 'teams', 'feedback', 'analytics'].includes(s.view) && d.loading && !d.data ? React.createElement(Loading, null) : d.error ? React.createElement(ErrorBox, { message: d.error, retry: d.reload }) : React.createElement(React.Fragment, null,
                    s.view === 'overview' && d.data && React.createElement(Overview, { d: d.data, b: b }),
                    " ",
                    s.view === 'teams' && d.data && React.createElement(Teams, { d: d.data, b: b }),
                    " ",
                    s.view === 'feedback' && d.data && React.createElement(Feedback, { d: d.data, b: b }),
                    " ",
                    s.view === 'analytics' && d.data && React.createElement(Analytics, { d: d.data, b: b }),
                    " ",
                    s.view === 'interventions' && React.createElement(Interventions, { b: b }),
                    " ",
                    s.view === 'impact' && React.createElement(Impact, { b: b }),
                    " ",
                    s.view === 'governance' && React.createElement(Governance, { b: b, d: d.data })),
                React.createElement("footer", { className: "canvas-footer" },
                    React.createElement("span", null, "ActionLoop AI \u00B7 Evidence \u2192 Action \u2192 Learning"),
                    React.createElement("span", null, "No employee-level surveillance. No autonomous employment decisions."))),
            React.createElement(AgentSidebar, { b: b, d: d.data })),
        React.createElement(ProposalModal, { b: b }),
        React.createElement(EvidenceDrawer, null),
        profile && React.createElement(Profile, { b: b, onClose: () => setProfile(false), onLogout: onLogout }),
        " ",
        showNotifications && React.createElement(Modal, { title: "Workspace notifications", onClose: () => setShowNotifications(false) }, notifications.data?.length ? notifications.data.map(n => React.createElement("div", { className: "lesson", key: n.id },
            React.createElement("h3", null, n.title ?? human(n.kind ?? 'Workflow update')),
            React.createElement("p", null, n.message ?? n.text),
            React.createElement("small", null, n.created_at),
            n.entity_id && React.createElement(Button, { secondary: true, onClick: () => { setState({ view: 'interventions', selectedIntervention: n.entity_id }); setShowNotifications(false); } }, "Open intervention"))) : React.createElement(Empty, { title: "No notifications in your scope" }, "Approval and execution updates will appear here.")));
}
function App() {
    const [user, setUser] = React.useState(principal()), [screen, setScreen] = React.useState('landing'), [checking, setChecking] = React.useState(true);
    const s = useStore();
    React.useEffect(() => { let live = true; renew().then(ok => { if (live) {
        if (ok)
            setUser(principal());
        setChecking(false);
    } }); return () => { live = false; }; }, []);
    React.useEffect(() => { if (!s.toast)
        return; const t = setTimeout(() => setState({ toast: null }), 8000); return () => clearTimeout(t); }, [s.toast]);
    async function logout() { try {
        await post('/auth/logout');
    }
    catch { } clearSession(); clearStore(); setUser(null); setScreen('login'); }
    return React.createElement(React.Fragment, null,
        checking ? React.createElement("div", { className: "app-loading" },
            React.createElement(Brand, { dark: true }),
            React.createElement(Loading, { label: "Opening your local workspace\u2026" })) : user ? React.createElement(Workspace, { user: user, onLogout: logout }) : screen === 'login' ? React.createElement(Login, { onSuccess: u => { clearStore(); setUser(u); }, onBack: () => setScreen('landing') }) : React.createElement(Landing, { onEnter: () => setScreen('login') }),
        " ",
        s.toast && React.createElement("div", { className: "toast", role: "status" },
            React.createElement("span", null, s.toast),
            React.createElement("button", { "aria-label": "Dismiss notification", onClick: () => setState({ toast: null }) }, "\u00D7")));
}
ReactDOM.createRoot(document.getElementById('root')).render(React.createElement(App, null));
//# sourceMappingURL=main.js.map