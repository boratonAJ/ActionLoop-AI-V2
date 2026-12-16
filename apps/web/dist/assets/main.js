import { GrowthWorkspace, GrowthPlanFields, GrowthEvaluationDetails, evaluationMetric } from './growth.js';
import { ReportingWorkspace } from './reporting.js';
import { LiveStatusPanel, LiveIssue, LearningSupport, ApprovedGuidance } from './agent_support.js';
import { DatasetOnboarding } from './onboarding.js';
import { SourceSystems, TrialWorkbench, BenefitLedger, DeploymentStatus } from './platform.js';
import { APIError, api, post, useQuery, setSession, principal, renew, clearSession, download } from './api.js';
import { useStore, getState, setState, filters, resetFilters, restoreFilters, applyAgent, askQuestion, askDashboard, refresh, toast, clearStore, query } from './store.js';
import { LineChart, Bars, Scatter, Histogram, Heatmap, DataTable, ReadableValue, fmt } from './charts.js';
const titles = { overview: 'Executive overview', teams: 'Team health & performance', feedback: 'Feedback intelligence', interventions: 'Interventions & approvals', impact: 'Impact & learning', analytics: 'Analytics workbench', governance: 'Data & governance', reporting: 'Management reporting & accountability', growth: 'Growth & development' };
const analystRoles = ['org_admin', 'platform_admin', 'hr_partner', 'people_analyst'];
const reviewerRoles = ['org_admin', 'platform_admin', 'hr_partner', 'approver'];
const editorRoles = [...analystRoles, 'team_manager'];
const workflowRefreshInterval = 10000;
const costLabels = { software: 'Software', implementation: 'Implementation', integration: 'Integration', training: 'Training', management_time: 'Management time', evaluation: 'Evaluation', delivery: 'Operational delivery' };
function human(s) { return s.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase()); }
function money(n) { return n.toLocaleString(undefined, { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }); }
function inSelectedScope(b, context, teamId) { const team = b.teams.find(t => t.id === teamId); if (!team)
    return false; const dep = b.departments.find(d => d.id === team.department_id); return (!context.team_ids.length || context.team_ids.includes(teamId)) && (!context.department_id || team.department_id === context.department_id) && (!context.unit_id || dep?.unit_id === context.unit_id); }
function scopeName(b, context) {
    if (context.team_ids.length === 1)
        return b.teams.find(team => team.id === context.team_ids[0])?.name ?? 'Selected team';
    if (context.team_ids.length)
        return `${context.team_ids.length} selected teams`;
    return b.departments.find(department => department.id === context.department_id)?.name
        ?? b.units.find(unit => unit.id === context.unit_id)?.name ?? 'All authorized teams';
}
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
        React.createElement("circle", { cx: "12", cy: "12", r: "1" })), chevron: React.createElement("path", { d: "m8 4 8 8-8 8" }), expand: React.createElement("path", { d: "M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5" }), split: React.createElement("path", { d: "M3 5h18v14H3zM14 5v14" }), minimize: React.createElement("path", { d: "M5 12h14" }), download: React.createElement(React.Fragment, null,
        React.createElement("path", { d: "M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4" })) }; return React.createElement("svg", { width: "20", height: "20", viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: "1.7", strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": "true" }, paths[name] ?? paths.chart); }
function Button({ children, onClick, secondary = false, disabled = false, type = 'button', className = '', ...rest }) { return React.createElement("button", { type: type, className: (secondary ? 'button secondary' : 'button') + ' ' + className, disabled: disabled, onClick: onClick, ...rest }, children); }
function Panel({ title, eyebrow, action, children, className = '', headingId }) { return React.createElement("section", { className: 'panel ' + className },
    React.createElement("div", { className: "panel-heading" },
        React.createElement("div", null,
            eyebrow && React.createElement("span", { className: "eyebrow" }, eyebrow),
            React.createElement("h2", { id: headingId, tabIndex: headingId ? -1 : undefined }, title)),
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
async function openEvidence(id, reading) {
    const user = principal();
    try {
        const value = await api('/evidence/' + id);
        if (!user || principal()?.id !== user.id || principal()?.org_id !== user.org_id)
            return;
        setState({ evidence: { ...value, kind: 'metric', ...reading } });
    }
    catch (e) {
        toast(e.message);
    }
}
async function openDocument(id, approvedOnly = false) {
    try {
        const value = await api('/knowledge/' + id + (approvedOnly ? '?approved_only=true' : ''));
        setState({ evidence: { kind: 'document', ...value, showAuditDetails: !approvedOnly } });
    }
    catch (e) {
        toast(e.message);
    }
}
const openApprovedDocument = (id) => openDocument(id, true);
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
                    React.createElement("p", null, "Follow a fictional business question from evidence through approval and evaluation.")),
                React.createElement(Button, { onClick: onEnter },
                    "Open ActionLoop AI ",
                    React.createElement(Icon, { name: "arrow" })))),
        React.createElement("footer", { className: "landing-footer" },
            React.createElement(Brand, { compact: true }),
            React.createElement("span", null, "Synthetic demonstration \u00B7 Not organizational validation or production acceptance")));
}
const demoAccounts = [
    ['admin', 'Administrator'], ['analyst', 'Analyst'], ['approver', 'Approver'], ['executive', 'Executive'],
    ['manager', 'Team manager'], ['hr', 'HR partner'], ['reviewer1', 'Reviewer 1'], ['reviewer2', 'Reviewer 2'],
    ['auditor', 'Auditor'], ['care', 'Northstar Care administrator'], ['factory', 'Atlas Manufacturing administrator'],
];
function Login({ onSuccess, onBack }) {
    const emailInput = React.useRef(null);
    const passwordInput = React.useRef(null);
    const credentialsInput = React.useRef(null);
    const [busy, setBusy] = React.useState(false), [error, setError] = React.useState('');
    const [filling, setFilling] = React.useState(false), [visible, setVisible] = React.useState(false), [fileNotice, setFileNotice] = React.useState('');
    const localDemo = ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname);
    function chooseRole(role) {
        if (!role || !emailInput.current || !passwordInput.current)
            return;
        emailInput.current.value = role + '@actionloop.local';
        passwordInput.current.value = '';
        setVisible(false);
        setError('');
        setFileNotice('');
        passwordInput.current.focus();
    }
    function chooseCredentialsFile() {
        if (!emailInput.current?.value.trim()) {
            setError('Choose a workspace account or enter your email first.');
            emailInput.current?.focus();
            return;
        }
        credentialsInput.current?.click();
    }
    async function fillFromFile(input) {
        const file = input.files?.[0];
        input.value = '';
        if (!file)
            return;
        const email = emailInput.current?.value.trim().toLowerCase();
        if (passwordInput.current)
            passwordInput.current.value = '';
        setFilling(true);
        setError('');
        setFileNotice('');
        setVisible(false);
        try {
            if (file.size > 32 * 1024)
                throw new Error();
            const contents = await file.text();
            const entry = contents.split(/\r?\n/).map(line => line.trim().match(/^([^\s]+@actionloop\.local)[ \t]+([^\s]+)$/i))
                .filter(matches => matches?.[1].toLowerCase() === email);
            if (entry.length !== 1 || !entry[0]) {
                setError('The selected file has no unique entry for this email.');
                return;
            }
            if (emailInput.current?.value.trim().toLowerCase() !== email || !passwordInput.current)
                return;
            passwordInput.current.value = entry[0][2];
            setFileNotice('Password filled for ' + email + '. Select Enter workspace to sign in.');
            passwordInput.current.focus();
        }
        catch {
            setError('Could not read the sign-in file. Try another file or enter your password.');
        }
        finally {
            setFilling(false);
        }
    }
    async function submit(e) {
        e.preventDefault();
        if (busy || filling)
            return;
        const fields = new FormData(e.currentTarget);
        const email = fields.get('email'), password = fields.get('password');
        setBusy(true);
        setError('');
        setFileNotice('');
        setVisible(false);
        try {
            const r = await post('/auth/login', { email, password });
            setSession(r.access_token, r.user);
            onSuccess(r.user);
        }
        catch (err) {
            if (err instanceof APIError && err.status === 401 && localDemo) {
                setError('Email or password is incorrect. Check the account and try again.');
            }
            else
                setError(err instanceof Error ? err.message : 'Sign-in failed. Try again.');
        }
        finally {
            setBusy(false);
        }
    }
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
                React.createElement("h2", null, "Sign in to ActionLoop"),
                !localDemo && React.createElement("p", { className: "muted" }, "Use the workspace account provided by your administrator."),
                localDemo && React.createElement("label", null,
                    "Workspace account",
                    React.createElement("select", { defaultValue: "", disabled: busy || filling, onChange: (event) => { chooseRole(event.currentTarget.value); event.currentTarget.value = ''; } },
                        React.createElement("option", { value: "" }, "Select an account or enter your email"),
                        demoAccounts.map(([key, label]) => React.createElement("option", { key: key, value: key }, label)))),
                React.createElement("label", null,
                    "Email",
                    React.createElement("input", { ref: emailInput, autoFocus: true, name: "email", type: "email", autoComplete: "username", required: true, readOnly: busy || filling, onInput: () => {
                            if (fileNotice && passwordInput.current)
                                passwordInput.current.value = '';
                            setFileNotice('');
                        } })),
                React.createElement("label", null,
                    "Password",
                    React.createElement("input", { ref: passwordInput, name: "password", type: visible ? 'text' : 'password', autoComplete: "current-password", required: true, readOnly: busy || filling })),
                React.createElement("div", { className: "login-password-actions" },
                    React.createElement("button", { className: "link", type: "button", "aria-pressed": visible, onClick: () => setVisible(value => !value) }, visible ? 'Hide password' : 'Show password'),
                    localDemo && React.createElement("button", { className: "link", type: "button", disabled: busy || filling, onClick: chooseCredentialsFile }, filling ? 'Reading file…' : 'Use a sign-in file')),
                localDemo && React.createElement("input", { ref: credentialsInput, type: "file", accept: ".txt,text/plain", hidden: true, onChange: (event) => void fillFromFile(event.currentTarget) }),
                error && React.createElement("div", { className: "error-inline", role: "alert" }, error),
                fileNotice && React.createElement("p", { className: "login-status", role: "status" }, fileNotice),
                React.createElement(Button, { type: "submit", disabled: busy || filling },
                    busy ? 'Signing in…' : 'Enter workspace',
                    React.createElement(Icon, { name: "arrow" })))));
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
const contextualMetrics = new Set(['engagement', 'participation', 'productivity', 'quality', 'absence_rate', 'turnover_rate', 'customer_satisfaction', 'safety_incidents']);
function DashboardAsk({ orgId, source, metric, period, lag, method }) {
    const context = useStore().context;
    return React.createElement("button", { type: "button", className: "link dashboard-ask", disabled: context.period !== period, onClick: () => askDashboard({ org_id: orgId, source_id: source, metric, lag, method }) }, "Ask ActionLoop about this");
}
function Kpi({ metric, orgId }) {
    const change = metric.change, good = typeof change === 'number' && (metric.direction === 'lower' ? change < 0 : change > 0);
    const numeric = typeof metric.value === 'number';
    return React.createElement("article", { className: "kpi-card" },
        React.createElement("div", { className: "kpi-label" },
            React.createElement("span", null, metric.label),
            React.createElement("span", { className: "metric-info", title: metric.definition, tabIndex: 0 }, "i")),
        React.createElement("div", { className: "kpi-value" },
            numeric ? fmt(metric.value, metric.unit === 'actions' || metric.unit === 'teams' || metric.unit === 'count' ? 0 : 1) : '—',
            React.createElement("small", null, metric.unit === '%' ? '%' : metric.unit === 'points' ? ' / 100' : metric.unit === 'index' ? ' index points' : '')),
        React.createElement("div", { className: "kpi-change" }, typeof change === 'number' ? React.createElement("span", { className: good ? 'positive' : 'negative' },
            change >= 0 ? '↑' : '↓',
            " ",
            fmt(Math.abs(change), 1),
            " ",
            metric.unit === '%' ? 'percentage points' : 'points',
            " ",
            React.createElement("small", null, "vs. previous quarter")) : React.createElement("span", { className: "muted" }, metric.period === 'current workflow state' ? 'Current workflow state' : 'No comparable previous value')),
        contextualMetrics.has(metric.key) && React.createElement(DashboardAsk, { orgId: orgId, source: 'kpi:' + metric.key, metric: metric.key, period: metric.period }),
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
                    React.createElement("td", { className: (r.delta ?? 0) < 0 ? 'negative' : 'positive' }, r.delta !== null ? (r.delta >= 0 ? '+' : '') + fmt(r.delta) + ' points' : 'Not comparable'),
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
    const scope = scopeName(b, useStore().context);
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "kpi-grid primary-kpis" }, first.map(k => React.createElement(Kpi, { key: k, orgId: b.user.org_id, metric: d.kpis.find(m => m.key === k) }))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Engagement & business performance", eyebrow: "OBSERVE", action: React.createElement(Badge, { tone: "teal" },
                    "Observed \u00B7 ",
                    d.trend.length,
                    " quarters") },
                React.createElement(LineChart, { data: d.trend, series: [{ key: 'engagement', label: 'Engagement', unit: 'points' }, { key: 'productivity', label: 'Productivity', unit: 'index' }], title: "Engagement and productivity by quarter", scope: scope, onPoint: r => filters({ period: r.period }) }),
                React.createElement(SourceNote, null, "Separate axes and units. A shared trend is not evidence of a causal relationship."),
                React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:engagement_trend", metric: "engagement", period: d.period })),
            React.createElement(Panel, { title: "Where to focus", eyebrow: "DIAGNOSE", action: React.createElement("button", { className: "link", onClick: () => setState({ view: 'teams' }) }, "All teams \u2192") },
                React.createElement(Bars, { data: d.teams.slice(0, 5), label: "team", value: "score", title: "Highest attention scores", max: 100 }),
                React.createElement("div", { className: "inline-note" }, "Ranked using deterioration, persistence, operational change, dimensions and response coverage\u2014not low engagement alone."))),
        React.createElement("div", { className: "kpi-grid secondary-kpis" }, secondary.map(k => React.createElement(Kpi, { key: k, orgId: b.user.org_id, metric: d.kpis.find(m => m.key === k) }))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Department comparison", action: React.createElement(Badge, null,
                    d.departments.length,
                    " eligible departments") },
                React.createElement(Bars, { data: d.departments, label: "department", value: "engagement", title: "Engagement by department", max: 100 }),
                React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:department_comparison", metric: "engagement", period: d.period })),
            React.createElement(Panel, { title: "Organizational attention matrix", action: React.createElement("button", { className: "link", onClick: () => askQuestion('Which team needs attention this quarter, and why?') }, "Ask ActionLoop \u2197") },
                React.createElement(Scatter, { data: d.teams, title: "Engagement versus absenteeism", context: `${scope} · ${d.period}`, onSelect: r => { filters({ team_ids: [r.team_id] }); setState({ view: 'teams' }); } }),
                React.createElement(SourceNote, null, "Each point represents one released team. Amber indicates a score at or above the review threshold."),
                React.createElement("div", { className: "insight-callout" },
                    React.createElement("span", { className: "ai-glyph" }, "\u2726"),
                    React.createElement("p", null,
                        React.createElement("strong", null, "Start with the evidence."),
                        " ",
                        top ? `${top.team} has the highest relative attention score in this view.` : 'No teams are currently rankable.',
                        " Ask the assistant to inspect the contributing factors.")))),
        React.createElement(Panel, { title: "Team comparison", eyebrow: "EXPLORE THE ORGANIZATION", action: React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:team_comparison", metric: "engagement", period: d.period }) },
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
    const scope = scopeName(b, useStore().context);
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
            React.createElement(Panel, { title: "Engagement history", action: React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:engagement_trend", metric: "engagement", period: d.period }) },
                React.createElement(LineChart, { data: d.trend, series: [{ key: 'engagement', label: 'Engagement', unit: 'points' }], title: "Engagement index by quarter", scope: scope })),
            React.createElement(Panel, { title: "Engagement dimensions" },
                React.createElement(Bars, { data: d.dimensions, title: "Dimension score", max: 100 }))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Workforce outcomes", action: React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:workforce_outcomes", metric: "absence_rate", period: d.period }) },
                React.createElement(LineChart, { data: d.trend, series: [{ key: 'absence_rate', label: 'Absenteeism', unit: '%' }, { key: 'turnover_rate', label: 'Turnover', unit: '%' }], title: "Absenteeism and voluntary turnover by quarter", scope: scope })),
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
                React.createElement(Button, { onClick: () => askQuestion('What intervention should we prioritize for this team?', true) },
                    React.createElement(Icon, { name: "target" }),
                    " Review an intervention suggestion"))),
        !team && React.createElement(Panel, { title: "Eligible teams" },
            React.createElement(TeamTable, { rows: d.teams, b: b })),
        React.createElement(CoverageNotice, { d: d }));
}
function ModelReviewDetails({ metrics }) {
    const classes = (metrics.class_order ?? []);
    const rows = classes.flatMap(theme => {
        const metric = metrics.classification_report?.[theme];
        return metric ? [{ theme, precision: metric.precision, recall: metric.recall, f1: metric['f1-score'], sample: metric.support }] : [];
    });
    const confusion = (metrics.confusion_matrix ?? []).map((row, index) => ({ theme: classes[index], ...Object.fromEntries(classes.map((name, column) => [name, row[column]])) }));
    return React.createElement("details", null,
        React.createElement("summary", null, "Model performance and limits"),
        React.createElement("dl", { className: "plain-details" },
            React.createElement("dt", null, "Training and test separation"),
            React.createElement("dd", null, metrics.split),
            React.createElement("dt", null, "Groups of matching comments"),
            React.createElement("dd", null,
                metrics.train_groups,
                " in training \u00B7 ",
                metrics.test_groups,
                " in testing"),
            React.createElement("dt", null, "Release checks"),
            React.createElement("dd", null, metrics.release_gate_passed ? 'Passed. Independent review is still required.' : 'The model did not meet all release checks.')),
        rows.length > 0 && React.createElement(DataTable, { rows: rows, summary: "View scores by feedback theme", columns: [{ key: 'theme', label: 'Feedback theme' }, { key: 'precision', label: 'Precision' }, { key: 'recall', label: 'Recall' }, { key: 'f1', label: 'F1 score' }, { key: 'sample', label: 'Test examples' }] }),
        confusion.length > 0 && React.createElement(DataTable, { rows: confusion, summary: "View assigned versus predicted themes", columns: [{ key: 'theme', label: 'Reviewed theme' }, ...classes.map(name => ({ key: name, label: name }))] }),
        metrics.limitations?.length > 0 && React.createElement("ul", null, metrics.limitations.map((text) => React.createElement("li", { key: text }, text))));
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
                React.createElement(ModelReviewDetails, { metrics: m.metrics }),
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
const teamDistributionDescriptions = {
    engagement: 'Survey engagement score for each team, in points.',
    participation: 'Share of eligible team members who completed the survey.',
    turnover_rate: 'Voluntary departures as a share of the team’s average headcount.',
    absence_rate: 'Absence days as a share of the team’s scheduled working days.',
    productivity: 'Team output on a standardized index, with 100 as the reference level.',
    quality: 'Reported operational quality score for each team, shown as a percentage.',
    customer_satisfaction: 'Reported customer satisfaction score for each team, in points.',
    safety_incidents: 'Number of safety incidents recorded for each team in the quarter.',
};
function OutcomeDistributions({ d, b }) {
    const privacyCount = d.quality.current_suppressed_teams;
    const scope = scopeName(b, useStore().context);
    return React.createElement("section", { className: "distribution-section", id: "team-outcome-distributions", "aria-labelledby": "team-distribution-title" },
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", { id: "team-distribution-title" }, "How outcomes vary across teams"),
                React.createElement("p", null,
                    scope,
                    " \u00B7 ",
                    d.period,
                    ". Each team with a released value counts once for each metric."))),
        React.createElement("p", { className: "distribution-guide" }, "Read across a row from the value range to the team count. A longer bar means a larger share of the teams included for that metric."),
        React.createElement("div", { className: "grid-two distributions" }, Object.entries(d.distributions).map(([key, data]) => {
            const title = b.metrics[key]?.label ?? human(key), unit = b.metrics[key]?.unit ?? '';
            const included = data.reduce((sum, range) => sum + range.count, 0);
            const missing = d.quality.current_eligible_teams - included;
            return React.createElement(Panel, { key: key, title: title, className: "distribution-card" },
                React.createElement("p", { className: "distribution-description" }, teamDistributionDescriptions[key] ?? b.metrics[key]?.definition),
                React.createElement(Histogram, { data: data, title: title, unit: unit }),
                React.createElement("p", { className: "distribution-coverage" },
                    privacyCount,
                    " ",
                    privacyCount === 1 ? 'team' : 'teams',
                    " withheld for privacy \u00B7 ",
                    missing,
                    " released ",
                    missing === 1 ? 'team' : 'teams',
                    " missing this value"));
        })));
}
function Analytics({ d, b }) {
    const s = useStore();
    const [outcome, setOutcome] = React.useState('turnover_rate'), [lag, setLag] = React.useState(0), [method, setMethod] = React.useState('correlation');
    React.useEffect(() => { if (s.result?.intent === 'association') {
        setOutcome(s.result.data.outcome ?? 'turnover_rate');
        setLag(s.result.data.lag ?? 0);
        setMethod(s.result.data.method ?? 'correlation');
    } }, [s.result]);
    const analysis = useQuery('/analytics/association?' + query(s.context) + `&outcome=${outcome}&lag=${lag}&method=${method}`, s.refreshTick);
    const associations = analysis.data?.rows ?? [];
    const scope = scopeName(b, s.context);
    const chartContext = `${scope} · ${d.period}`;
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Explore relationships. Keep the caveats."),
                React.createElement("p", null, "All calculations use persisted, authorized observations. No employee-level risk scoring.")),
            React.createElement(Badge, { tone: "violet" }, "Analytical, not causal")),
        React.createElement(Panel, { title: "Engagement-to-performance associations", headingId: "association-evidence", action: analysis.data && !analysis.error && React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:dimension_association", metric: outcome, period: d.period, lag: lag, method: method }) },
            React.createElement("div", { className: "control-row" },
                React.createElement("label", null,
                    "Outcome",
                    React.createElement("select", { value: outcome, onChange: (e) => { setOutcome(e.target.value); filters({}); } }, ['turnover_rate', 'absence_rate', 'productivity', 'quality', 'customer_satisfaction'].map(k => React.createElement("option", { key: k, value: k }, b.metrics[k].label)))),
                React.createElement("label", null,
                    "Outcome lag",
                    React.createElement("select", { value: lag, onChange: (e) => { setLag(Number(e.target.value)); filters({}); } },
                        React.createElement("option", { value: 0 }, "Same quarter"),
                        [1, 2, 3, 4].map(l => React.createElement("option", { key: l, value: l },
                            l,
                            " quarter",
                            l !== 1 ? 's' : '',
                            " later")))),
                React.createElement("label", null,
                    "Method",
                    React.createElement("select", { value: method, onChange: (e) => { setMethod(e.target.value); filters({}); } },
                        React.createElement("option", { value: "correlation" }, "Pearson and Spearman correlations"),
                        React.createElement("option", { value: "fixed_effects" }, "Team and quarter fixed effects")))),
            analysis.loading && React.createElement(Loading, { label: "Calculating authorized associations\u2026" }),
            analysis.error && React.createElement(ErrorBox, { message: analysis.error, retry: analysis.reload }),
            analysis.data && React.createElement("figure", { className: "labeled-chart association-chart" },
                React.createElement("figcaption", null,
                    React.createElement("strong", null,
                        b.metrics[outcome].label,
                        " by engagement dimension"),
                    React.createElement("span", null,
                        scope,
                        " \u00B7 Historical observations through ",
                        d.period)),
                associations.length > 0 && React.createElement(React.Fragment, null,
                    React.createElement("p", { className: "chart-axis-description" }, "Horizontal axis: Spearman rank correlation (unitless, \u22121 to +1). Vertical axis: engagement dimension."),
                    React.createElement(Bars, { data: associations, label: "dimension", value: "spearman", title: "Spearman rank correlation by engagement dimension", max: 1, signed: true, showTable: false }),
                    React.createElement("p", { className: "source-note" }, "Bars left of zero indicate an inverse relationship. Bars right of zero indicate the measures tend to rise together. Each pair uses team-level observations."),
                    React.createElement(DataTable, { rows: associations, columns: [{ key: 'dimension', label: 'Dimension' }, { key: 'pearson', label: 'Pearson correlation' }, { key: 'spearman', label: 'Spearman rank correlation' }, { key: 'n', label: 'Team-quarter pairs' }, { key: 'teams', label: 'Teams' }, ...(method === 'fixed_effects' ? [{ key: 'coefficient', label: 'Adjusted coefficient' }, { key: 'ci_low', label: '95% interval lower' }, { key: 'ci_high', label: '95% interval upper' }] : [])] })),
                associations.length > 0
                    ? React.createElement(React.Fragment, null,
                        React.createElement("p", { className: "inline-note amber" }, "Use these associations to guide investigation. They cannot establish cause."),
                        React.createElement("details", null,
                            React.createElement("summary", null, "Data and method limits"),
                            React.createElement("p", null, analysis.data.limitation)))
                    : React.createElement("p", { className: "inline-note amber" }, analysis.data.limitation))),
        React.createElement("div", { className: "grid-two" },
            React.createElement(Panel, { title: "Engagement\u2013productivity quadrant" },
                React.createElement(Scatter, { data: d.teams, x: "delta", y: "productivity_delta", xLabel: "Engagement change (points)", yLabel: "Productivity change (index points)", title: "Quarter-over-quarter engagement versus productivity change", context: chartContext, onSelect: r => filters({ team_ids: [r.team_id] }) }),
                React.createElement(SourceNote, null, "Bottom-right teams improved engagement without productivity improvement. Incompatible comparisons are excluded.")),
            React.createElement(Panel, { title: "Operational quality & engagement" },
                React.createElement(Scatter, { data: d.teams, y: "quality", yLabel: "Operational quality (%)", title: "Engagement versus operational quality", context: chartContext, onSelect: r => filters({ team_ids: [r.team_id] }) }))),
        React.createElement(Panel, { title: "Workforce outcome history", action: React.createElement(DashboardAsk, { orgId: b.user.org_id, source: "chart:workforce_outcomes", metric: "turnover_rate", period: d.period }) },
            React.createElement(LineChart, { data: d.trend, series: [{ key: 'turnover_rate', label: 'Voluntary turnover', unit: '%' }, { key: 'absence_rate', label: 'Absenteeism', unit: '%' }], title: "Voluntary turnover and absenteeism by quarter", scope: scope })),
        React.createElement(OutcomeDistributions, { d: d, b: b }),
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
const liveModeStorageKey = 'actionloop:live-mode';
function readLiveMode() {
    try {
        return sessionStorage.getItem(liveModeStorageKey);
    }
    catch {
        return null;
    }
}
function rememberLiveMode(selection) {
    try {
        if (selection)
            sessionStorage.setItem(liveModeStorageKey, selection);
        else
            sessionStorage.removeItem(liveModeStorageKey);
    }
    catch {
        // The switch still works when browser storage is unavailable.
    }
}
function QuestionTime({ value }) {
    if (!value)
        return null;
    const date = new Date(value);
    if (!Number.isFinite(date.getTime()))
        return null;
    return React.createElement("time", { className: "question-time", dateTime: value }, date.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }));
}
const nextInvestigation = 'What should I investigate next?';
function chartQuestions(item) {
    return item.source_id === 'chart:dimension_association'
        ? ['What does this result mean?', nextInvestigation, 'What are the limitations of this comparison?']
        : ['Why did this metric change?', 'Which team contributed most to this result?', nextInvestigation, 'What are the limitations of this comparison?'];
}
function QuestionChoices({ questions, onAsk, onEdit, disabled = false, highlightFirst = false }) {
    return React.createElement("div", { className: "starter-questions" }, questions.map((text, index) => React.createElement("div", { className: "starter-option", key: text },
        React.createElement(Button, { secondary: !highlightFirst || index > 0, disabled: disabled, onClick: () => onAsk(text) }, text),
        React.createElement("button", { className: "link", type: "button", disabled: disabled, "aria-label": `Edit question: ${text}`, onClick: () => onEdit(text) }, "Edit"))));
}
function AgentSidebar({ b, d, layout, onLayoutChange, onNavigate }) {
    const s = useStore();
    const [tab, setTab] = React.useState('Insights'), [question, setQuestion] = React.useState(''), [busy, setBusy] = React.useState(false), [error, setError] = React.useState('');
    const [liveSelection, setLiveSelection] = React.useState(readLiveMode);
    const [messages, setMessages] = React.useState([]), [activeTurnId, setActiveTurnId] = React.useState(null), [deleting, setDeleting] = React.useState(false);
    const historyRequest = React.useRef(null), deletePending = React.useRef(false), deletedTurns = React.useRef(new Set());
    const focusAfterAnswer = React.useRef(null);
    const liveHistory = useQuery('/agent/live-status');
    const [showLiveStatus, setShowLiveStatus] = React.useState(false);
    const statusAnchor = React.useRef(null);
    const controller = React.useRef(null);
    const historyGroup = React.useRef(null);
    const assistantBody = React.useRef(null);
    const lastRequest = React.useRef(0);
    const [dashboard, setDashboard] = React.useState(null);
    const [growthContext, setGrowthContext] = React.useState(null);
    const [starter, setStarter] = React.useState(null);
    const activeDataset = s.onboardingContext;
    const previousDataset = React.useRef(activeDataset);
    const activeDashboard = !activeDataset && dashboard?.filters === s.context ? dashboard : null;
    const activeGrowth = !activeDataset && !activeDashboard && growthContext?.filters === s.context ? growthContext : null;
    const activeStarter = starter?.context === s.context ? starter.text : null;
    const [clarification, setPendingClarification] = React.useState(null);
    const thread = React.useRef(null);
    const pendingClarification = clarification?.context === s.context && clarification.dataset === activeDataset ? clarification.value : null;
    const { id: userId, org_id: organizationId } = b.user;
    const liveIdentity = JSON.stringify([organizationId, userId, b.model_mode ?? 'openai']);
    const live = b.live_ai_enabled && liveSelection === liveIdentity;
    const mockPreview = b.model_mode === 'mock';
    const liveModeLabel = mockPreview ? 'Offline model preview' : 'Live AI';
    function changeLiveMode(next) {
        const selection = next ? liveIdentity : null;
        setLiveSelection(selection);
        rememberLiveMode(selection);
        setShowLiveStatus(true);
        liveHistory.reload();
        requestAnimationFrame(() => statusAnchor.current?.scrollIntoView({ block: 'nearest' }));
    }
    React.useEffect(() => {
        const request = new AbortController();
        historyRequest.current = request;
        api('/agent/history', { signal: request.signal }).then(saved => {
            if (request.signal.aborted)
                return;
            saved = saved.filter(turn => !deletedTurns.current.has(turn.id));
            setMessages(current => [...saved.filter(turn => !current.some(message => message.id === turn.id)), ...current]);
        }).catch(e => { if (!request.signal.aborted)
            setError(e.message); });
        return () => request.abort();
    }, [userId, organizationId]);
    React.useEffect(() => {
        if (historyGroup.current)
            historyGroup.current.open = false;
        const body = assistantBody.current, origin = focusAfterAnswer.current;
        focusAfterAnswer.current = null;
        if (body)
            body.scrollTop = 0;
        if (origin && (document.activeElement === origin || document.activeElement === document.body)) {
            body?.querySelector('.conversation [data-response-heading]')?.focus({ preventScroll: true });
        }
    }, [activeTurnId]);
    React.useEffect(() => () => { controller.current?.abort(); if ('speechSynthesis' in window)
        speechSynthesis.cancel(); }, []);
    function cancelRequest() { controller.current?.abort(); setBusy(false); }
    function editQuestion(text) {
        setTab('Ask');
        setQuestion(text);
        requestAnimationFrame(() => {
            const input = document.querySelector('#ask-input');
            input?.focus();
            input?.setSelectionRange(text.length, text.length);
        });
    }
    async function deleteHistory(id) {
        if (busy || deletePending.current)
            return;
        if (!id && !window.confirm('Delete all your saved Ask ActionLoop questions and answers?'))
            return;
        deletePending.current = true;
        setDeleting(true);
        setError('');
        try {
            await api(id ? '/agent/history/' + encodeURIComponent(id) : '/agent/history', { method: 'DELETE' });
            if (principal()?.id !== userId || principal()?.org_id !== organizationId)
                return;
            if (id)
                deletedTurns.current.add(id);
            else
                historyRequest.current?.abort();
            setMessages(current => id ? current.filter(turn => turn.id !== id) : []);
            if (!id || activeTurnId === id)
                setActiveTurnId(null);
            if (!id || thread.current?.turnId === id) {
                thread.current = null;
                setPendingClarification(null);
            }
            if (!id || getState().result?.turn_id === id)
                setState({ result: null });
            if (!id) {
                setDashboard(null);
                setGrowthContext(null);
            }
            toast(id ? 'Question deleted.' : 'Conversation history cleared.');
        }
        catch (e) {
            setError(e.message);
        }
        finally {
            deletePending.current = false;
            setDeleting(false);
        }
    }
    const send = React.useCallback(async (text, choiceId, source = activeDashboard, growthSource = activeGrowth) => {
        if (!text.trim() || deletePending.current)
            return;
        controller.current?.abort();
        const request = new AbortController();
        controller.current = request;
        const { context, questionRequest, onboardingContext } = getState();
        const requestLive = live && !onboardingContext;
        const previousTurn = thread.current;
        const origin = document.activeElement instanceof HTMLElement ? document.activeElement : null;
        if ((source && source.filters !== context) || (growthSource && growthSource.filters !== context)) {
            setBusy(false);
            return;
        }
        const replyTo = !source && previousTurn?.growth === growthSource && previousTurn?.context === context && previousTurn.dataset === onboardingContext ? previousTurn.turnId : undefined;
        if (choiceId && !replyTo) {
            setBusy(false);
            return;
        }
        const isCurrentRequest = () => {
            const user = principal();
            return controller.current === request && !request.signal.aborted && user?.id === userId && user.org_id === organizationId;
        };
        // Filter changes and workspace resets replace this snapshot, even if a revision number is reused.
        const hasCurrentContext = () => getState().context === context && getState().questionRequest === questionRequest && getState().onboardingContext === onboardingContext;
        setBusy(true);
        setError('');
        setTab('Ask');
        setQuestion('');
        let refreshLiveStatus = false;
        try {
            const response = await api('/agent/ask', { method: 'POST', body: JSON.stringify({
                    question: text, context, live: requestLive, conversation_id: previousTurn?.conversationId, reply_to: replyTo, choice_id: choiceId, dashboard_context: source ?? undefined, growth_context: growthSource ?? undefined, onboarding_context: source || growthSource ? undefined : onboardingContext ?? undefined
                }), signal: request.signal });
            if (!isCurrentRequest() || !hasCurrentContext() || !applyAgent(response))
                return;
            if (response.conversation_id && response.turn_id) {
                thread.current = { conversationId: response.conversation_id, turnId: response.turn_id, context: getState().context, dataset: onboardingContext, growth: growthSource };
            }
            const id = response.turn_id ?? String(Date.now());
            focusAfterAnswer.current = origin?.closest('.agent-composer, .clarification-card, .dashboard-followups, .answer-guide, .question-starter') ? origin : null;
            setMessages(old => [...old, { id, question: text, response, created_at: response.created_at }]);
            setActiveTurnId(id);
            setPendingClarification(response.clarification ? { value: response.clarification, context, dataset: onboardingContext } : null);
            refreshLiveStatus = true;
        }
        catch (e) {
            if (isCurrentRequest() && hasCurrentContext() && e.name !== 'AbortError') {
                setError(e.message);
                setQuestion(text);
                refreshLiveStatus = true;
            }
        }
        finally {
            if (isCurrentRequest()) {
                setBusy(false);
                if (requestLive && refreshLiveStatus) {
                    liveHistory.reload();
                    setShowLiveStatus(true);
                }
            }
        }
    }, [live, userId, organizationId, activeDashboard, activeGrowth]);
    function sendGeneralQuestion(text) { setDashboard(null); setGrowthContext(null); send(text, undefined, null, null); }
    function editGeneralQuestion(text) { setDashboard(null); setGrowthContext(null); editQuestion(text); }
    React.useEffect(() => {
        if (previousDataset.current === activeDataset)
            return;
        previousDataset.current = activeDataset;
        controller.current?.abort();
        if (activeDataset)
            setTab('Ask');
        setBusy(false);
        setError('');
        setDashboard(null);
        setGrowthContext(null);
        setStarter(null);
        setPendingClarification(null);
        setActiveTurnId(null);
    }, [activeDataset]);
    React.useEffect(() => {
        if (!dashboard || activeDashboard)
            return;
        controller.current?.abort();
        setBusy(false);
        setDashboard(null);
        setQuestion('');
    }, [dashboard, activeDashboard]);
    React.useEffect(() => {
        if (!growthContext || activeGrowth)
            return;
        controller.current?.abort();
        setBusy(false);
        setGrowthContext(null);
    }, [growthContext, activeGrowth]);
    React.useEffect(() => {
        const pending = s.questionRequest;
        if (deleting || !pending || pending.id === lastRequest.current)
            return;
        lastRequest.current = pending.id;
        if ('focus' in pending) {
            setTab('Ask');
            requestAnimationFrame(() => document.getElementById('ask-input')?.focus());
        }
        else if ('dashboard' in pending) {
            if (pending.dashboard.filters !== getState().context)
                return;
            cancelRequest();
            setDashboard(pending.dashboard);
            setGrowthContext(null);
            thread.current = null;
            setStarter(null);
            setPendingClarification(null);
            setActiveTurnId(null);
            setError('');
            setQuestion(chartQuestions(pending.dashboard)[0]);
            setTab('Ask');
            requestAnimationFrame(() => assistantBody.current?.querySelector('.question-starter h3')?.focus());
        }
        else if ('growth' in pending) {
            if (pending.growth.filters !== getState().context)
                return;
            setDashboard(null);
            setGrowthContext(pending.growth);
            setStarter(null);
            thread.current = null;
            setPendingClarification(null);
            send(pending.text, undefined, null, pending.growth);
        }
        else if (pending.draft) {
            cancelRequest();
            setDashboard(null);
            setGrowthContext(null);
            thread.current = null;
            setPendingClarification(null);
            setActiveTurnId(null);
            setError('');
            setStarter({ text: pending.text, context: getState().context });
            setQuestion(pending.text);
            setTab('Ask');
            requestAnimationFrame(() => assistantBody.current?.querySelector('.question-starter h3')?.focus());
        }
        else {
            setDashboard(null);
            setGrowthContext(null);
            setStarter(null);
            send(pending.text, undefined, null, null);
        }
    }, [s.questionRequest, send, deleting]);
    const contextLabel = scopeName(b, s.context);
    const attentionQuestion = 'Which team needs attention this quarter, and why?';
    const recommendationQuestion = 'What intervention should we prioritize for this team?';
    const qlist = ['What changed in engagement this quarter?', attentionQuestion, 'Compare teams by engagement',
        'What feedback themes are increasing?', 'What does approved guidance say about workload scheduling?',
        'Which engagement dimensions changed the most?',
        'How has attendance changed?', 'How has productivity changed?', 'What factors are associated with performance?',
        'Which intervention should we evaluate?', recommendationQuestion, 'What have we learned from previous interventions?'];
    const activeMessage = messages.find(turn => turn.id === activeTurnId);
    const previousMessages = messages.filter(turn => turn.id !== activeTurnId).reverse();
    const latest = (activeMessage ?? messages.at(-1))?.response;
    const currentTurn = thread.current?.context === s.context && thread.current.dataset === activeDataset ? activeMessage?.response : undefined;
    const openMatchingChart = currentTurn?.intent === 'association' && s.result === currentTurn
        ? () => onNavigate('analytics', 'association-evidence') : undefined;
    const remove = (turn) => React.createElement("button", { className: "remove-question", type: "button", "aria-label": `Delete question: ${turn.question}`, title: "Delete question", disabled: busy || deleting, onClick: () => void deleteHistory(turn.id) },
        React.createElement(Icon, { name: "close" }));
    const lastDashboard = currentTurn?.dashboard_context;
    const currentDashboardResult = activeDashboard && lastDashboard &&
        lastDashboard.source_id === activeDashboard.source_id && lastDashboard.metric === activeDashboard.metric &&
        (lastDashboard.lag ?? undefined) === activeDashboard.lag && (lastDashboard.method ?? undefined) === activeDashboard.method;
    const showChartStarter = activeDashboard && !currentDashboardResult;
    const startingQuestions = showChartStarter ? chartQuestions(activeDashboard) : activeStarter && !activeMessage ? [activeStarter] : [];
    const followUps = currentTurn?.follow_up_questions ?? [];
    const dashboardMetric = activeDashboard ? b.metrics[activeDashboard.metric]?.label ?? human(activeDashboard.metric) : null;
    const tabs = ['Insights', 'Ask', 'Act', 'Plan'];
    return React.createElement("aside", { id: "workspace-assistant", className: "agent-sidebar", hidden: layout === 'dashboard', "aria-label": "Ask ActionLoop persistent assistant" },
        React.createElement("div", { className: "agent-header" },
            React.createElement("span", { className: "assistant-symbol", "aria-hidden": "true" }, "\u2726"),
            React.createElement("h2", null, "Ask ActionLoop"),
            React.createElement("div", { className: "assistant-layout-controls", role: "group", "aria-label": "Workspace layout" },
                React.createElement("button", { type: "button", "data-layout-toggle": true, "aria-controls": "workspace-dashboard workspace-assistant", onClick: () => onLayoutChange(layout === 'assistant' ? 'split' : 'assistant') },
                    React.createElement(Icon, { name: layout === 'assistant' ? 'split' : 'expand' }),
                    layout === 'assistant' ? 'Split view' : 'Full width'),
                React.createElement("button", { type: "button", "aria-controls": "workspace-assistant", onClick: () => onLayoutChange('dashboard') },
                    React.createElement(Icon, { name: "minimize" }),
                    "Hide"))),
        React.createElement("div", { className: "agent-context" },
            React.createElement("span", { className: "status-dot" }),
            React.createElement("span", null, activeDataset ? (activeDataset.dataset_id ? 'Dataset onboarding · Open dataset' : 'Dataset onboarding') : `${s.context.period} · ${contextLabel}`)),
        React.createElement("div", { className: "agent-tabs", role: "tablist", "aria-label": "Assistant views" }, tabs.map((t, index) => React.createElement("button", { key: t, id: `assistant-tab-${t}`, type: "button", role: "tab", "aria-selected": tab === t, "aria-controls": "assistant-panel", tabIndex: tab === t ? 0 : -1, onClick: () => setTab(t), onKeyDown: (event) => {
                const next = { ArrowLeft: (index + tabs.length - 1) % tabs.length, ArrowRight: (index + 1) % tabs.length, Home: 0, End: tabs.length - 1 };
                if (!Object.hasOwn(next, event.key))
                    return;
                event.preventDefault();
                const target = tabs[next[event.key]];
                setTab(target);
                document.getElementById(`assistant-tab-${target}`)?.focus();
            } }, t))),
        React.createElement("div", { className: "agent-body", id: "assistant-panel", role: "tabpanel", "aria-labelledby": `assistant-tab-${tab}`, ref: assistantBody },
            React.createElement("span", { className: "sr-only", role: "status" }, !busy && tab === 'Ask' && (pendingClarification ? 'Choose an answer to continue.' : activeMessage ? 'ActionLoop answer ready.' : '')),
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
                    React.createElement(Button, { onClick: () => sendGeneralQuestion(attentionQuestion) },
                        "Find the team to review ",
                        React.createElement(Icon, { name: "arrow" }))),
                React.createElement("div", { className: "quick-questions" },
                    React.createElement("h3", null, "Good questions to start with"),
                    React.createElement(QuestionChoices, { questions: qlist.slice(0, 5), onAsk: sendGeneralQuestion, onEdit: editGeneralQuestion, disabled: busy || deleting }),
                    React.createElement("details", null,
                        React.createElement("summary", null, "More questions for managers"),
                        React.createElement(QuestionChoices, { questions: qlist.slice(5), onAsk: sendGeneralQuestion, onEdit: editGeneralQuestion, disabled: busy || deleting })))),
            tab === 'Ask' && React.createElement(React.Fragment, null,
                activeGrowth && React.createElement("div", { className: "dashboard-anchor" },
                    React.createElement("span", null,
                        "Selected growth measure \u00B7 ",
                        activeGrowth.filters.period),
                    React.createElement("button", { className: "link", type: "button", onClick: () => { cancelRequest(); setGrowthContext(null); thread.current = null; } }, "Clear growth context")),
                activeDashboard && React.createElement("div", { className: "dashboard-anchor" },
                    React.createElement("span", null,
                        "About ",
                        React.createElement("strong", null, dashboardMetric),
                        " \u00B7 ",
                        activeDashboard.filters.period),
                    React.createElement("button", { className: "link", type: "button", "aria-label": "Clear dashboard context", onClick: () => { cancelRequest(); setDashboard(null); setQuestion(''); } }, "Clear")),
                !busy && startingQuestions.length > 0 && React.createElement("section", { className: "question-starter", "aria-label": "Start a guided question" },
                    React.createElement("h3", { tabIndex: -1 }, showChartStarter ? 'Explore this result' : 'Start with this question'),
                    React.createElement("p", null, "Choose a question to start. You can edit the wording before sending."),
                    React.createElement(QuestionChoices, { questions: startingQuestions, onAsk: send, onEdit: editQuestion, disabled: deleting, highlightFirst: true })),
                messages.length > 0 && React.createElement("div", { className: "question-history" },
                    previousMessages.length > 0 && React.createElement("details", { ref: historyGroup },
                        React.createElement("summary", null,
                            "Previous questions (",
                            previousMessages.length,
                            ")"),
                        previousMessages.map(turn => React.createElement("div", { className: "saved-question", key: turn.id },
                            React.createElement("details", null,
                                React.createElement("summary", null,
                                    turn.question,
                                    React.createElement(QuestionTime, { value: turn.created_at })),
                                React.createElement(ResponseCard, { result: turn.response, canPropose: editorRoles.includes(b.user.role), canVerify: analystRoles.includes(b.user.role) })),
                            remove(turn)))),
                    React.createElement("button", { className: "link clear-history", type: "button", disabled: busy || deleting, onClick: () => void deleteHistory() }, "Clear history")),
                !activeMessage && !busy && !startingQuestions.length && React.createElement(Empty, { title: "Ask in your own words" }, activeDataset ? 'Ask about file formats, field mapping, validation or what your dataset can answer.' : 'Describe what you’re trying to understand. ActionLoop uses the current filters and asks for clarification when it needs a measure or comparison.'),
                activeMessage && React.createElement("div", { className: "conversation", key: activeMessage.id },
                    React.createElement("div", { className: "user-message" },
                        React.createElement("div", null,
                            activeMessage.question,
                            React.createElement(QuestionTime, { value: activeMessage.created_at })),
                        React.createElement("div", { className: "question-controls" },
                            React.createElement("button", { className: "link", type: "button", disabled: busy || deleting, onClick: () => editQuestion(activeMessage.question) }, "Edit question"),
                            remove(activeMessage))),
                    pendingClarification ? React.createElement("article", { className: "assistant-answer clarification-card", role: "group", "aria-label": "Answer clarification" },
                        React.createElement("span", { className: "eyebrow" }, "CLARIFY YOUR QUESTION"),
                        React.createElement("h3", { tabIndex: -1, "data-response-heading": true }, pendingClarification.prompt),
                        React.createElement("p", { className: "interpreted-question" },
                            React.createElement("b", null, "Interpreted question:"),
                            " ",
                            pendingClarification.interpreted_question),
                        React.createElement("div", { className: "clarification-choices" }, pendingClarification.choices.map(choice => React.createElement("button", { type: "button", key: choice.id, disabled: busy || deleting, onClick: () => send(choice.label, choice.id) }, choice.label)))) : React.createElement(ResponseCard, { result: activeMessage.response, canPropose: editorRoles.includes(b.user.role), canVerify: analystRoles.includes(b.user.role), openMatchingChart: openMatchingChart, guide: currentTurn ? { question: activeMessage.question, disabled: busy || deleting, onAsk: send, onEdit: editQuestion } : undefined }))),
            tab === 'Act' && React.createElement(React.Fragment, null,
                React.createElement("article", { className: "assistant-card" },
                    React.createElement("h3", null, "Actions remain human-governed"),
                    React.createElement("p", null, "The assistant can propose\u2014not approve or execute\u2014an intervention. Every consequential state change is authorized by the backend."),
                    React.createElement(Button, { secondary: true, onClick: () => setState({ view: 'interventions' }) }, "Open the approval & execution workspace")),
                latest?.proposal ? React.createElement(ProposalSummary, { result: latest, canPropose: editorRoles.includes(b.user.role) }) : React.createElement(Button, { onClick: () => sendGeneralQuestion(recommendationQuestion) }, "Suggest an intervention for this view")),
            tab === 'Plan' && React.createElement(React.Fragment, null,
                latest?.proposal ? React.createElement(ProposalSummary, { result: latest, canPropose: editorRoles.includes(b.user.role) }) : React.createElement("article", { className: "assistant-card" },
                    React.createElement("h3", null, "A measurable plan starts with evidence."),
                    React.createElement("p", null, "Ask for an intervention recommendation. The plan will include an owner, cost assumptions, dates, risks and an evaluation strategy."),
                    React.createElement(Button, { onClick: () => sendGeneralQuestion(recommendationQuestion) }, "Build an evidence-linked suggestion")),
                React.createElement("div", { className: "inline-note" }, "Suggested replay dates and costs are editable fictional assumptions. They are never an automatic execution or a verified impact forecast.")),
            tab === 'Ask' && !pendingClarification && followUps.length > 0 && React.createElement("details", { className: "quick-questions dashboard-followups" },
                React.createElement("summary", null, "More questions about this result"),
                React.createElement(QuestionChoices, { questions: followUps, onAsk: send, onEdit: editQuestion, disabled: busy || deleting })),
            busy && React.createElement("div", { className: "assistant-working" },
                React.createElement(Loading, { label: "Analyzing authorized evidence\u2026" }),
                React.createElement("button", { className: "link", onClick: cancelRequest }, "Cancel request")),
            error && React.createElement(ErrorBox, { message: error })),
        React.createElement("form", { className: "agent-composer", onSubmit: (e) => { e.preventDefault(); send(question); } },
            React.createElement("label", { className: "sr-only", htmlFor: "ask-input" }, "Ask ActionLoop"),
            React.createElement("div", { className: "compose-box" },
                React.createElement("textarea", { id: "ask-input", "data-testid": "ask-input", rows: 2, value: question, maxLength: 1200, onChange: (e) => setQuestion(e.target.value), placeholder: pendingClarification ? 'Type an answer or choose an option…' : activeDataset ? 'What would you like to know about this step?' : 'Ask in your own words…', onKeyDown: (e) => { if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        if (!busy)
                            send(question);
                    } } }),
                React.createElement("button", { "aria-label": "Send question", "data-testid": "send-question", disabled: busy || deleting || !question.trim() },
                    React.createElement(Icon, { name: "send" }))),
            React.createElement("label", { className: "live-toggle", hidden: !!activeDataset, "data-available": b.live_ai_enabled },
                React.createElement("span", { className: "live-mode-copy" },
                    React.createElement("strong", null, liveModeLabel),
                    React.createElement("small", { id: "live-mode-help" },
                        b.live_ai_enabled && b.model_mode === 'azure' && 'Azure OpenAI · ',
                        b.live_ai_enabled ? (live ? (mockPreview ? 'Preview for your next question' : 'Eligible questions may use API credits') : 'Local analysis is active')
                            : 'Local analysis is active. Live mode requires server setup and workspace approval.')),
                React.createElement("span", { className: "live-mode-control" },
                    React.createElement("span", { "aria-hidden": "true" }, b.live_ai_enabled ? (live ? 'On' : 'Off') : 'Unavailable'),
                    React.createElement("input", { type: "checkbox", role: "switch", "aria-label": liveModeLabel, "aria-describedby": "live-mode-help", "data-testid": "live-ai-toggle", checked: live, disabled: !b.live_ai_enabled, onChange: (event) => changeLiveMode(event.currentTarget.checked) }))),
            " ",
            React.createElement("div", { className: "agent-footer" },
                React.createElement("span", null, "Evidence first. Human approval always."))));
}
function AnswerText({ value, showNextSteps = false }) {
    const steps = value.recommended_next_steps;
    return React.createElement(React.Fragment, null,
        React.createElement("p", { className: "answer-summary" }, value.summary),
        value.observations.length > 0 && React.createElement("div", { className: "answer-observations" }, value.observations.map((text, index) => React.createElement("p", { key: index }, text))),
        value.possible_explanations.map((text, index) => React.createElement("p", { key: index }, text)),
        value.uncertainties.length > 0 && React.createElement("details", { className: "uncertainty" },
            React.createElement("summary", null, "Evidence limitations"),
            value.uncertainties.map((text, index) => React.createElement("p", { key: index }, text))),
        steps.length > 0 && (showNextSteps
            ? React.createElement("div", { className: "answer-next-steps" },
                React.createElement("strong", null,
                    "Next step",
                    steps.length > 1 ? 's' : ''),
                React.createElement("ul", null, steps.map(text => React.createElement("li", { key: text }, text))))
            : React.createElement("details", null,
                React.createElement("summary", null, "Evidence-linked next steps"),
                steps.map(text => React.createElement("p", { key: text }, text)))));
}
function EvidenceSummary({ value, association = false }) {
    const [primaryLimit, ...otherLimits] = value.limitations;
    const visibleLimit = association ? 'The same teams contribute observations across quarters. Use these associations to guide investigation. They cannot establish cause.' : primaryLimit;
    return React.createElement("section", { className: "analytical-evidence", "aria-label": "Calculated evidence" },
        React.createElement("h4", { tabIndex: -1, "data-response-heading": true }, "Calculated evidence"),
        React.createElement("dl", { className: "evidence-at-a-glance" },
            React.createElement("div", null,
                React.createElement("dt", null, "Scope"),
                React.createElement("dd", null, value.scope)),
            React.createElement("div", null,
                React.createElement("dt", null, "Reporting quarter"),
                React.createElement("dd", null, value.period)),
            React.createElement("div", null,
                React.createElement("dt", null, "Eligible observations"),
                React.createElement("dd", null, value.sample)),
            React.createElement("div", null,
                React.createElement("dt", null, "Method"),
                React.createElement("dd", null, value.method))),
        visibleLimit && React.createElement("p", { className: "evidence-limit" },
            React.createElement("strong", null, "Limitations"),
            " ",
            visibleLimit),
        React.createElement("details", null,
            React.createElement("summary", null, "How this was calculated"),
            React.createElement("dl", null,
                React.createElement("dt", null, "Metric definition"),
                React.createElement("dd", null,
                    React.createElement("strong", null, value.metric),
                    ". ",
                    value.definition),
                React.createElement("dt", null, "Comparison baseline"),
                React.createElement("dd", null, value.baseline),
                (association ? value.limitations : otherLimits).length > 0 && React.createElement(React.Fragment, null,
                    React.createElement("dt", null, "Additional limitations"),
                    React.createElement("dd", null, (association ? value.limitations : otherLimits).map(text => React.createElement("p", { key: text }, text)))),
                React.createElement("dt", null, "Data source"),
                React.createElement("dd", null, value.source_type))));
}
const chartSubjects = { engagement: 'Engagement', association: 'Engagement associations', quadrant: 'Engagement and productivity changes',
    dimensions: 'Survey dimensions', themes: 'Feedback themes', learning: 'Reviewed lessons', evaluation: 'Intervention results', absence_rate: 'Absenteeism',
    participation: 'Survey participation', turnover_rate: 'Voluntary turnover', productivity: 'Productivity', quality: 'Operational quality', customer_satisfaction: 'Customer satisfaction', safety_incidents: 'Safety incidents' };
function AnswerPreparation({ result, scopeLabel, live }) {
    const analysis = result.analytical_evidence;
    const chartLabels = Array.from(new Set(result.visualization_plan.charts.map(chart => chartSubjects[chart.metric]).filter(Boolean)));
    return React.createElement("details", { className: "answer-preparation" },
        React.createElement("summary", null, "How this answer was prepared"),
        React.createElement("dl", { className: "plain-details" },
            React.createElement("dt", null, "Question and scope"),
            React.createElement("dd", null,
                analysis?.scope ?? `${scopeLabel} scope`,
                " \u00B7 ",
                analysis?.period ?? result.context.period),
            React.createElement("dt", null, "What was checked"),
            React.createElement("dd", null, result.clarification ? 'ActionLoop is waiting for your clarification before analyzing this question.'
                : analysis ? React.createElement(React.Fragment, null,
                    analysis.method,
                    ". ",
                    analysis.sample,
                    ".")
                    : result.intent === 'abstain' ? 'The question or available data needs more detail. See the answer for what to provide.'
                        : result.evidence_ids.length ? 'The answer has linked evidence snapshots. Open View evidence to inspect the supporting records.'
                            : 'See the answer for the available evidence and its limits.'),
            result.retrieval?.status === 'conflict' && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Approved guidance"),
                React.createElement("dd", null, "Relevant sources disagree. Review the passages in Why this answer?")),
            result.retrieval?.status === 'no_match' && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Approved guidance"),
                React.createElement("dd", null, "No sufficiently relevant approved guidance was found.")),
            result.retrieval?.status === 'matched' && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Approved guidance"),
                React.createElement("dd", null, "Supporting passages are available in Why this answer?")),
            result.dashboard_context ? React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Dashboard context"),
                React.createElement("dd", null, "This question refers to the dashboard metric and filters saved with this answer."))
                : chartLabels.length > 0 && React.createElement(React.Fragment, null,
                    React.createElement("dt", null, "Related dashboard views"),
                    React.createElement("dd", null, chartLabels.join(', '))),
            live && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "AI explanation"),
                React.createElement("dd", null, "The explanation was checked against the calculated evidence shown with this answer."))));
}
function AnswerGuide({ result, guide, visit, canSave, canPropose }) {
    const [index, setIndex] = React.useState(0);
    const heading = React.useRef(null);
    const evidence = result.analytical_evidence;
    const steps = [];
    const sourceStep = result.data.investigation_step;
    const specificSteps = (result.local_answer ?? result.answer).recommended_next_steps;
    const suggest = (title, detail, question) => steps.push({ title, detail, question });
    const action = (title, detail, label, selector) => {
        if (visit)
            steps.push({ title, detail, action: { label, run: () => visit(selector) } });
    };
    if (result.dashboard_context && result.intent === 'dashboard') {
        if (sourceStep === 'next') {
            suggest('Check data coverage', specificSteps[0] ?? 'Check which observations were eligible before acting on the result.', 'Which observations are missing from this comparison?');
        }
        else if (sourceStep !== 'coverage') {
            suggest('Investigate this result', 'Use the same chart, measure and filters to choose what to check next.', nextInvestigation);
        }
    }
    else if (result.intent === 'trend' && result.data.change != null && result.follow_up_questions?.[0] !== guide.question) {
        const comparable = result.follow_up_questions?.[0];
        if (comparable)
            suggest('Compare with the baseline', 'Check the same measure against the previous reporting quarter.', comparable);
    }
    if (evidence && result.intent !== 'abstain') {
        if (visit)
            action('Review the evidence', specificSteps[0] ?? 'Check the scope, eligible observations, comparison baseline and limits before using the finding.', 'Open calculation details', '.analytical-evidence details');
        else
            steps.push({ title: 'Review the evidence', detail: 'Confirm that the reporting period and available observations match what you need.' });
    }
    if (result.citations.length) {
        action('Read the supporting guidance', 'Check the relevant passage and its applicability before using it in a decision.', 'Show approved sources', '.why-answer');
    }
    if (canSave) {
        action('Save what you verified', 'Record what you checked and any uncertainty so another person can review the finding later.', 'Open verification form', '.verify-insight');
    }
    if (result.proposal) {
        action('Decide whether to propose a pilot', 'Compare the pilot with the alternative. ' + (canPropose ? 'If the pilot is appropriate, open the editable draft and send it for independent approval.' : 'An authorized editor can prepare a draft for independent approval.'), 'Compare action options', '.proposal-summary');
    }
    else if (result.intent === 'evaluation' && result.data.intervention_id) {
        steps.push({ title: 'Review the final decision', detail: 'Open the intervention to review its timeline and record or inspect its disposition.',
            action: { label: 'Open intervention', run: () => openIntervention(result.data.intervention_id) } });
    }
    if (result.intent === 'abstain') {
        steps.push({ title: 'Refine the question', detail: specificSteps.join(' ') || 'Check the scope and choose a supported measure or comparison.',
            action: { label: 'Edit original question', run: () => guide.onEdit(guide.question) } });
    }
    else if (!steps.length) {
        steps.push({ title: 'Apply the guidance', detail: specificSteps.join(' ') || 'Read the result and confirm it covers the scope you need.' });
        const followUp = result.follow_up_questions?.find(text => text !== guide.question);
        if (followUp)
            suggest('Continue this task', 'Ask a focused follow-up about the same task.', followUp);
    }
    const step = steps[index];
    function goTo(value) { setIndex(value); requestAnimationFrame(() => heading.current?.focus({ preventScroll: true })); }
    return React.createElement("section", { className: "answer-guide", "aria-label": "Next steps" },
        React.createElement("div", { className: "guide-heading" },
            React.createElement("h3", { tabIndex: -1, ref: heading }, "Next steps"),
            step && steps.length > 1 && React.createElement("span", null,
                "Step ",
                index + 1,
                " of ",
                steps.length)),
        step ? React.createElement(React.Fragment, null,
            React.createElement("h4", null, step.title),
            React.createElement("p", null, step.detail),
            step.question && React.createElement("p", { className: "guided-question" }, step.question),
            React.createElement("div", { className: "guide-actions" },
                step.question && React.createElement(React.Fragment, null,
                    React.createElement(Button, { disabled: guide.disabled, onClick: () => guide.onAsk(step.question) },
                        "Next: ",
                        step.title),
                    React.createElement("button", { className: "link", type: "button", disabled: guide.disabled, onClick: () => guide.onEdit(step.question) }, "Edit question")),
                step.action && React.createElement(Button, { secondary: true, disabled: guide.disabled, onClick: step.action.run }, step.action.label),
                index > 0 && React.createElement("button", { className: "link", type: "button", disabled: guide.disabled, onClick: () => goTo(index - 1) }, "Back"),
                (!step.question || index < steps.length - 1) && React.createElement("button", { className: "link guide-advance", type: "button", disabled: guide.disabled, onClick: () => goTo(index + 1) }, index < steps.length - 1 ? (step.question ? 'Continue review' : 'Next step') : 'Finish review'))) : React.createElement(React.Fragment, null,
            React.createElement("p", { role: "status" },
                "Review complete. ",
                result.intent === 'abstain' ? 'You can reopen the steps to refine the question or check what data is needed.'
                    : result.proposal ? 'If you create a draft, follow its intervention record through approval, evaluation and a final decision.'
                        : result.analytical_evidence ? 'You can use this answer as a finding. A measured outcome is recorded when a linked intervention is evaluated.'
                            : 'This answer stays in your question history.'),
            React.createElement("button", { className: "link", type: "button", onClick: () => goTo(0) }, "Review steps again")));
}
function ResponseCard({ result, canPropose, canVerify, openMatchingChart, guide }) {
    if (result.intent === 'onboarding')
        return React.createElement("article", { className: "assistant-answer" },
            React.createElement("h4", { tabIndex: -1, "data-response-heading": true }, "Dataset guidance"),
            React.createElement(AnswerText, { value: result.answer, showNextSteps: !guide }),
            guide && React.createElement(AnswerGuide, { result: result, guide: guide }));
    return React.createElement(AnalyticalResponse, { result: result, canPropose: canPropose, canVerify: canVerify, openMatchingChart: openMatchingChart, guide: guide });
}
function AnalyticalResponse({ result, canPropose, canVerify, openMatchingChart, guide }) {
    const scopeLabel = result.scope_label ?? (result.context.team_ids.length ? 'Team' : result.context.department_id ? 'Department' : result.context.unit_id ? 'Business unit' : 'Organization');
    const mock = result.provider?.mode === 'mock_grounded_narrative';
    const accepted = result.live_status?.state === 'success' || (!result.live_status && result.provider?.mode === 'live_grounded_narrative');
    const issue = result.live_status?.issue;
    const [insightId, setInsightId] = React.useState(null);
    const card = React.useRef(null);
    const canSave = !!(canVerify && result.turn_id && result.intent !== 'abstain' && result.analytical_evidence && result.evidence_ids.length);
    function visit(selector) {
        const section = card.current?.querySelector(selector);
        if (!section)
            return;
        if (section instanceof HTMLDetailsElement)
            section.open = true;
        section.scrollIntoView({ block: 'nearest' });
        (section.querySelector('summary,h3,[tabindex="-1"]') ?? section).focus({ preventScroll: true });
    }
    return React.createElement("article", { className: "assistant-answer", ref: card },
        React.createElement("div", { className: "answer-label" },
            React.createElement("span", null, "\u2726 ACTIONLOOP"),
            React.createElement(Badge, { tone: "violet" }, human(result.intent)),
            React.createElement(Badge, null,
                scopeLabel,
                " scope"),
            result.data_classification === 'synthetic' && React.createElement(Badge, null, "Fictional demonstration")),
        result.interpreted_question && React.createElement("p", { className: "interpreted-question" },
            React.createElement("b", null, "Interpreted question:"),
            " ",
            result.interpreted_question),
        guide && React.createElement("button", { type: "button", className: "link jump-to-guide", onClick: () => visit('.answer-guide') }, "Go to next steps"),
        issue && React.createElement("div", { className: "hybrid-fallback", role: "status" },
            React.createElement("strong", null, "Local answer retained \u2014 live explanation not used"),
            React.createElement("p", null, "Your local answer and calculated evidence are available."),
            React.createElement(LiveIssue, { issue: issue })),
        result.analytical_evidence && React.createElement(EvidenceSummary, { value: result.analytical_evidence, association: result.intent === 'association' && result.data.rows?.length > 0 }),
        React.createElement("h4", { tabIndex: -1, "data-response-heading": true }, accepted ? (mock ? 'Offline model preview' : 'AI-assisted evidence presentation') : result.intent === 'guidance' ? 'Approved guidance lookup' : 'What the evidence shows'),
        React.createElement(AnswerText, { value: result.answer, showNextSteps: !guide && result.intent === 'abstain' && !result.clarification }),
        guide && React.createElement(AnswerGuide, { result: result, guide: guide, visit: visit, canSave: canSave, canPropose: canPropose }),
        accepted && result.local_answer && React.createElement("details", { className: "local-analytical-reference", open: true, "data-testid": "local-reference" },
            React.createElement("summary", null, "Local analytical reference \u2014 same evidence"),
            React.createElement("p", { className: "muted" }, "Calculated before the live request. This is the authoritative numeric reference, not an independent corroborating study."),
            React.createElement(AnswerText, { value: result.local_answer })),
        React.createElement("div", { className: "evidence-pills" },
            openMatchingChart && React.createElement("button", { type: "button", onClick: openMatchingChart },
                React.createElement(Icon, { name: "chart" }),
                " Open matching dashboard chart"),
            result.evidence_ids.map((id, i) => React.createElement("button", { type: "button", key: id, onClick: () => openEvidence(id, { analysis: result.analytical_evidence, finding: result.local_answer ?? (accepted ? null : result.answer) }) },
                React.createElement(Icon, { name: "book" }),
                " View evidence",
                result.evidence_ids.length > 1 ? ` ${i + 1}` : ''))),
        React.createElement("details", { className: "why-answer", open: result.intent === 'guidance' ? true : undefined },
            React.createElement("summary", null,
                React.createElement("span", null, "Why this answer?"),
                result.citations[0] && result.intent !== 'guidance' &&
                    React.createElement("small", { className: "guidance-preview" },
                        React.createElement("strong", null, "Approved guidance"),
                        " ",
                        result.citations[0].title,
                        result.citations.length > 1 ? ` + ${result.citations.length - 1} more` : '')),
            result.analytical_evidence && React.createElement("p", { className: "muted" }, "The calculation uses released records for the scope and period shown above."),
            accepted && React.createElement("p", { className: "muted" }, "This presentation uses the same calculated findings."),
            React.createElement(ApprovedGuidance, { passages: result.citations, retrieval: result.retrieval, openDocument: openApprovedDocument })),
        result.learning_support && React.createElement(LearningSupport, { support: result.learning_support, openDocument: openApprovedDocument }),
        canSave && React.createElement(VerifyInsight, { turnId: result.turn_id, saved: insightId, onSaved: setInsightId }),
        result.proposal && React.createElement(ProposalSummary, { result: result, canPropose: canPropose, insightId: insightId }),
        React.createElement("div", { className: "answer-meta" },
            React.createElement("span", null, accepted ? (mock ? 'Offline fixture' : 'Evidence-checked AI presentation') : result.intent === 'guidance' ? 'Approved knowledge search' : 'Local analysis'),
            React.createElement("button", { className: "link", onClick: () => narrate(result.answer.summary) }, "Read aloud")),
        result.intent !== 'guidance' && React.createElement(AnswerPreparation, { result: result, scopeLabel: scopeLabel, live: accepted }));
}
function VerifyInsight({ turnId, saved, onSaved }) {
    const [note, setNote] = React.useState(''), [busy, setBusy] = React.useState(false), [error, setError] = React.useState('');
    if (saved)
        return React.createElement("div", { className: "inline-note verify-insight", tabIndex: -1 },
            React.createElement("p", { role: "status" }, "Verified insight saved in the intervention workspace."),
            React.createElement("button", { className: "link", type: "button", onClick: () => setState({ view: 'interventions', selectedInsight: saved }) }, "Track this finding"));
    return React.createElement("details", { className: "verify-insight" },
        React.createElement("summary", null, "Verify & save insight"),
        React.createElement("form", { className: "form-stack", onSubmit: async (e) => {
                e.preventDefault();
                setBusy(true);
                setError('');
                try {
                    const insight = await post('/insights', { turn_id: turnId, verification_note: note });
                    refresh();
                    onSaved(insight.id);
                }
                catch (error) {
                    setError(error.message);
                }
                finally {
                    setBusy(false);
                }
            } },
            React.createElement("label", null,
                "Verification note",
                React.createElement("textarea", { required: true, minLength: 12, maxLength: 2000, value: note, onChange: (e) => setNote(e.target.value), placeholder: "Record what you checked in the evidence and what remains uncertain." })),
            error && React.createElement(ErrorBox, { message: error }),
            React.createElement(Button, { type: "submit", secondary: true, disabled: busy || note.trim().length < 12 }, "Save verified insight")));
}
function ProposalSummary({ result, canPropose, insightId }) {
    const proposal = result.proposal;
    if (!proposal)
        return null;
    const basis = result.action_basis;
    function open() {
        const { notice, ...req } = proposal;
        setState({ proposal: { ...req, insight_id: insightId ?? null } });
    }
    return React.createElement("section", { className: "proposal-summary", "aria-label": "Compare action options" },
        React.createElement("h3", { tabIndex: -1 }, "Compare action options"),
        basis ? React.createElement(React.Fragment, null,
            React.createElement("p", { className: "small muted" },
                basis.scope,
                " \u00B7 ",
                basis.period),
            React.createElement("p", null,
                React.createElement("strong", null, "Observed signal"),
                " ",
                basis.signal),
            React.createElement("ol", { className: "action-options" }, basis.options.map((option, index) => React.createElement("li", { key: option.title },
                React.createElement(Badge, { tone: index === 0 ? 'teal' : 'neutral' }, index === 0 ? 'Recommended pilot' : 'Alternative'),
                React.createElement("h4", null, option.title),
                React.createElement("p", null, option.description),
                React.createElement("p", null,
                    React.createElement("strong", null, index === 0 ? 'Why this pilot' : 'Trade-off'),
                    " ",
                    option.tradeoff)))),
            React.createElement("details", null,
                React.createElement("summary", null, "Recommendation basis"),
                React.createElement(ApprovedGuidance, { passages: result.citations, retrieval: result.retrieval, openDocument: openApprovedDocument }),
                React.createElement("h4", null, "Earlier evaluations"),
                basis.prior_evaluations.length ? React.createElement("ul", null, basis.prior_evaluations.map(item => React.createElement("li", { key: item.id },
                    React.createElement("button", { className: "link", type: "button", onClick: () => setState({ view: 'impact', selectedEvaluation: item.id }) },
                        item.title,
                        " \u00B7 ",
                        item.period),
                    " \u00B7 ",
                    human(item.method)))) : React.createElement("p", null, "No authorized earlier evaluation matches this team and outcome."),
                React.createElement("h4", null, "Uncertainty"),
                React.createElement("ul", null, basis.limitations.map(t => React.createElement("li", { key: t }, t))))) : React.createElement(React.Fragment, null,
            React.createElement("h4", null, proposal.title),
            React.createElement("p", null, proposal.mechanism)),
        React.createElement("p", null,
            React.createElement("strong", null, money(Object.values(proposal.costs).reduce((a, b) => a + b, 0))),
            " planned pilot cost"),
        canPropose && React.createElement(Button, { onClick: open },
            React.createElement(Icon, { name: "target" }),
            " Review & create draft"));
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
    const [p, setP] = React.useState(() => ({ ...structuredClone(initial), review_date: initial.review_date ?? '', safeguards: initial.safeguards ?? '' })), [busy, setBusy] = React.useState(false), [err, setErr] = React.useState('');
    const insights = useQuery(analystRoles.includes(b.user.role) ? '/insights' : null);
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
        b.organization.synthetic && React.createElement("div", { className: "inline-note amber" }, "Fictional demonstration. The dates refer to a historical replay with recorded team outcomes."),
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
                React.createElement("input", { type: "date", required: true, min: p.start_date, value: p.end_date, onChange: (e) => update({ end_date: e.target.value }) })),
            React.createElement("label", null,
                "Review date",
                React.createElement("input", { type: "date", required: true, min: p.end_date, value: p.review_date ?? '', onChange: (e) => update({ review_date: e.target.value }) }))),
        React.createElement("label", null,
            "Safeguards",
            React.createElement("textarea", { required: true, minLength: 12, maxLength: 2000, value: p.safeguards ?? '', onChange: (e) => update({ safeguards: e.target.value }) })),
        insights.data?.some(item => item.evidence_ids.every(id => p.evidence_ids.includes(id))) && React.createElement("label", null,
            "Linked verified insight",
            React.createElement("select", { value: p.insight_id ?? '', onChange: (e) => update({ insight_id: e.target.value || null }) },
                React.createElement("option", { value: "" }, "No linked insight"),
                insights.data.filter(item => item.evidence_ids.every(id => p.evidence_ids.includes(id))).map(item => React.createElement("option", { key: item.id, value: item.id }, item.finding.question)))),
        React.createElement("fieldset", null,
            React.createElement("legend", null, "Fully loaded costs in US dollars"),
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
                React.createElement(GrowthPlanFields, { b: b, plan: p.evaluation_plan, onChange: plan, onProtocol: protocol => setP(old => ({ ...old, start_date: protocol.start_date, end_date: protocol.end_date, review_date: protocol.review_date })) })),
            React.createElement("label", null,
                "Comparison teams",
                React.createElement("select", { multiple: true, size: 4, value: p.evaluation_plan.comparison_team_ids, onChange: (e) => plan({ comparison_team_ids: Array.from(e.target.selectedOptions, (o) => o.value) }) }, b.teams.filter(t => t.id !== p.team_id).map(t => React.createElement("option", { key: t.id, value: t.id }, t.name))),
                React.createElement("small", null, "Difference-in-differences requires a comparison team. Each baseline quarter must end before launch. Follow-up starts after the pilot ends.")),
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
function SourceDate({ value }) {
    const date = value ? new Date(value) : null;
    return value && date && Number.isFinite(date.getTime())
        ? React.createElement("time", { dateTime: value }, date.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' }))
        : 'Not recorded';
}
function KnowledgeDocument({ source }) {
    return React.createElement("article", { className: "knowledge-document" },
        React.createElement("dl", { className: "document-facts" },
            React.createElement("div", null,
                React.createElement("dt", null, "Approval status"),
                React.createElement("dd", null,
                    React.createElement(Status, { value: source.state }))),
            React.createElement("div", null,
                React.createElement("dt", null, "Version"),
                React.createElement("dd", null, source.version)),
            React.createElement("div", null,
                React.createElement("dt", null, "Added to knowledge base"),
                React.createElement("dd", null,
                    React.createElement(SourceDate, { value: source.created_at }))),
            source.expires_at && React.createElement("div", null,
                React.createElement("dt", null, "Expires"),
                React.createElement("dd", null,
                    React.createElement(SourceDate, { value: source.expires_at })))),
        React.createElement("div", { className: "document-text" }, source.body),
        source.showAuditDetails && React.createElement("details", { className: "document-audit" },
            React.createElement("summary", null, "Audit details"),
            React.createElement("dl", null,
                React.createElement("dt", null, "Document reference"),
                React.createElement("dd", null, source.id),
                source.parent_id && React.createElement(React.Fragment, null,
                    React.createElement("dt", null, "Previous version reference"),
                    React.createElement("dd", null, source.parent_id)),
                React.createElement("dt", null, "Owner reference"),
                React.createElement("dd", null, source.owner_id),
                source.reviewer_id && React.createElement(React.Fragment, null,
                    React.createElement("dt", null, "Reviewer reference"),
                    React.createElement("dd", null, source.reviewer_id)),
                React.createElement("dt", null, "Role restrictions"),
                React.createElement("dd", null, source.roles.length ? source.roles.map(human).join(', ') : 'None'),
                React.createElement("dt", null, "Team restrictions"),
                React.createElement("dd", null, source.team_ids.length ? source.team_ids.join(', ') : 'None'),
                React.createElement("dt", null, "Content fingerprint (SHA-256)"),
                React.createElement("dd", null, source.content_hash),
                React.createElement("dt", null, "External use of fictional data"),
                React.createElement("dd", null, source.synthetic_egress_ok ? 'Permitted by document setting' : 'Disabled by document setting'))));
}
const snapshotLabels = { attention: 'Team review priority', association: 'Engagement and outcome association', dimensions: 'Engagement dimensions', themes: 'Feedback themes', evaluation: 'Intervention outcome', learning: 'Reviewed lessons', quadrant: 'Engagement and productivity change' };
function CalculatedSource({ source, b }) {
    const analysis = source.analysis;
    const finding = source.finding;
    const count = source.team_ids.length;
    const team = count === 1 ? b.teams.find(team => team.id === source.team_ids[0])?.name : null;
    const snapshotScope = team ?? (count ? `${count} ${count === 1 ? 'team' : 'teams'}` : 'No team records');
    const metric = analysis?.metric ?? b.metrics[source.metric]?.label ?? snapshotLabels[source.metric] ?? human(source.metric);
    const saved = source.value;
    const hasSavedEngagement = typeof saved?.engagement === 'number' && ['attention', 'engagement'].includes(source.metric);
    const savedResponses = typeof saved?.responses === 'number' ? `${fmt(saved.responses, 0)} survey responses` : undefined;
    const limits = analysis?.limitations ?? finding?.uncertainties ?? [];
    return React.createElement("article", { className: "calculated-source" },
        React.createElement("div", { className: "source-tags" },
            React.createElement(Badge, { tone: "teal" }, "Calculated evidence"),
            b.organization.synthetic && React.createElement(Badge, null, "Fictional demonstration data")),
        React.createElement("h3", null, metric),
        React.createElement("dl", { className: "document-facts" },
            React.createElement("div", null,
                React.createElement("dt", null, "Analysis scope"),
                React.createElement("dd", null, analysis?.scope ?? b.organization.name)),
            React.createElement("div", null,
                React.createElement("dt", null, "Reporting period"),
                React.createElement("dd", null, analysis?.period ?? source.period)),
            React.createElement("div", null,
                React.createElement("dt", null, "Snapshot coverage"),
                React.createElement("dd", null, snapshotScope))),
        React.createElement("section", { className: "calculated-finding", "aria-label": "What the data showed" },
            React.createElement("h4", null, "What the data showed"),
            finding ? React.createElement(React.Fragment, null,
                React.createElement("p", null, finding.summary),
                finding.observations.length > 0 && React.createElement("ul", null, finding.observations.map((text, i) => React.createElement("li", { key: i }, text))))
                : hasSavedEngagement ? React.createElement("p", null,
                    "Engagement index was ",
                    React.createElement("strong", null,
                        fmt(saved.engagement),
                        " out of 100"),
                    savedResponses ? ` from ${savedResponses}` : '',
                    ".")
                    : React.createElement("p", null, "This snapshot records the scope and source. The original finding is unavailable here.")),
        React.createElement("section", { "aria-label": "How the result was calculated" },
            React.createElement("h4", null, "How the result was calculated"),
            React.createElement("dl", { className: "calculation-details" },
                (analysis?.sample ?? (hasSavedEngagement ? savedResponses : null)) && React.createElement(React.Fragment, null,
                    React.createElement("dt", null, "Eligible observations"),
                    React.createElement("dd", null, analysis?.sample ?? savedResponses)),
                analysis && React.createElement(React.Fragment, null,
                    React.createElement("dt", null, "Method"),
                    React.createElement("dd", null, analysis.method),
                    React.createElement("dt", null, "Comparison baseline"),
                    React.createElement("dd", null, analysis.baseline)),
                React.createElement("dt", null, "Metric definition"),
                React.createElement("dd", null, analysis?.definition ?? source.definition),
                React.createElement("dt", null, "Data source"),
                React.createElement("dd", null, analysis?.source_type ?? source.source))),
        limits.length > 0 && React.createElement("details", { className: "calculation-limits" },
            React.createElement("summary", null, "Data limits"),
            React.createElement("ul", null, limits.map((text, i) => React.createElement("li", { key: i }, text)))));
}
function EvidenceDrawer({ b }) {
    const { evidence } = useStore();
    if (!evidence)
        return null;
    const close = () => setState({ evidence: null });
    if (evidence.kind === 'document')
        return React.createElement(Modal, { title: evidence.title, onClose: close },
            React.createElement(KnowledgeDocument, { source: evidence }));
    return React.createElement(Modal, { title: "Source evidence", onClose: close },
        React.createElement(CalculatedSource, { source: evidence, b: b }));
}
function VerifiedInsightRegister({ b, interventions }) {
    const [open, setOpen] = React.useState(false);
    const { refreshTick, selectedInsight } = useStore();
    const items = useQuery(open ? '/insights' : null, refreshTick, workflowRefreshInterval);
    const focus = React.useRef(null);
    const focusedInsight = React.useRef(null);
    React.useEffect(() => { if (selectedInsight)
        setOpen(true); }, [selectedInsight]);
    React.useEffect(() => {
        if (!open || !selectedInsight) {
            focusedInsight.current = null;
            return;
        }
        if (focus.current && focusedInsight.current !== selectedInsight) {
            focusedInsight.current = selectedInsight;
            focus.current.focus();
        }
    }, [open, selectedInsight, items.data]);
    return React.createElement("details", { className: "panel verified-insights", open: open, onToggle: (e) => setOpen(e.currentTarget.open) },
        React.createElement("summary", null, "Verified insights"),
        items.loading ? React.createElement(Loading, null) : items.error ? React.createElement(ErrorBox, { message: items.error }) : items.data?.length ? items.data.map(item => {
            const finding = item.finding;
            const linked = interventions.filter(record => record.insight_id === item.id);
            return React.createElement("article", { className: "action-section", key: item.id, tabIndex: selectedInsight === item.id ? -1 : undefined, ref: selectedInsight === item.id ? focus : undefined },
                React.createElement("div", { className: "detail-meta" },
                    React.createElement(QuestionTime, { value: item.created_at }),
                    b.organization.synthetic && React.createElement(Badge, null, "Fictional demonstration")),
                React.createElement("h3", null, finding.question),
                React.createElement("p", null, finding.summary),
                React.createElement(EvidenceSummary, { value: finding.analysis }),
                React.createElement("p", null,
                    React.createElement("strong", null, "Analyst verification"),
                    " ",
                    item.verification_note),
                linked.length ? React.createElement("div", { className: "button-row" }, linked.map(record => React.createElement(Button, { key: record.id, secondary: true, onClick: () => openIntervention(record.id) },
                    record.title,
                    " \u00B7 ",
                    human(record.status))))
                    : React.createElement("p", { className: "muted" }, "Saved as a verified finding. An outcome will appear here when a linked intervention is evaluated."),
                React.createElement("div", { className: "evidence-pills" }, item.evidence_ids.map(id => React.createElement("button", { className: "link", key: id, type: "button", onClick: () => openEvidence(id, { analysis: finding.analysis, finding }) }, "View evidence"))),
                React.createElement(ApprovedGuidance, { passages: finding.citations, retrieval: finding.retrieval, openDocument: openApprovedDocument }));
        }) : React.createElement("p", null, "Open a calculated answer in Ask ActionLoop, review the evidence, and save your verification note."));
}
const decisionLabels = { submitted: 'Submitted for approval', under_review: 'Review started', approved: 'Approved', rejected: 'Rejected', revision_requested: 'Revision requested', draft: 'Returned to draft', active: 'Launched', completed: 'Completed', closed: 'Final review' };
const dispositionChoices = ['continue', 'adapt', 'stop', 'inconclusive'];
function openIntervention(id) {
    setState({ view: 'interventions', selectedIntervention: id });
    filters({ intervention_id: id });
}
function openInterventionResult(id, learning = false) {
    setState({ view: 'impact', selectedEvaluation: id, learningEvaluation: learning ? id : null });
}
const workflowStages = [
    ['Prepare', 'Proposer', 'Link the evidence, set the owner and dates, and submit. If a revision is requested, address the feedback, return to draft, and submit again.'],
    ['Review', 'Independent approver', 'Begin review, then approve, request a revision, or reject.'],
    ['Deliver', 'Proposer or coordinator', 'Launch the approved version, confirm tasks, log progress, and complete delivery.'],
    ['Evaluate', 'Analyst', 'Run the planned evaluation. Review baseline, follow-up, coverage and uncertainty.'],
    ['Close', 'Independent approver', 'Use the latest evaluation to record Continue, Adapt, Stop, or Inconclusive.'],
    ['Learn', 'Analyst and separate reviewer', 'Write a lesson from a calculated evaluation. Independent review makes the lesson available for reuse.'],
];
function InterventionWorkflow({ detail, b, onEdit, onEvaluate }) {
    const iv = detail.intervention, rights = detail.workflow, evaluation = detail.latest_evaluation;
    const approvedLesson = detail.lessons.find((lesson) => lesson.state === 'approved');
    const pendingLesson = detail.lessons.find((lesson) => lesson.state === 'draft');
    const final = [...detail.decisions].reverse().find((decision) => decision.to_status === 'closed');
    const feedback = [...detail.decisions].reverse().find((decision) => decision.to_status === 'revision_requested' || decision.to_status === 'rejected');
    const approvalOwner = 'Approver or another independent reviewer';
    const observed = evaluation?.result.status === 'calculated';
    const proposer = detail.proposer_name ? `Proposer (${detail.proposer_name})` : 'Proposer';
    const coordinator = `${proposer}, HR partner, or administrator`;
    const editAvailable = rights.can_edit && ['draft', 'revision_requested'].includes(iv.status);
    const reviewDateReady = b.organization.synthetic || !iv.review_date || rights.today >= iv.review_date;
    const tasksPending = !detail.tasks.length || detail.tasks.some((task) => !task.done);
    const todayLaunch = b.organization.synthetic || rights.today === iv.start_date;
    const todayComplete = b.organization.synthetic || rights.today >= iv.end_date;
    const jump = (id) => {
        const target = document.getElementById(id);
        target?.focus({ preventScroll: true });
        target?.scrollIntoView({ block: 'start' });
    };
    const decision = () => jump('intervention-decision');
    const tasks = () => jump('intervention-tasks');
    const stageByStatus = { draft: 0, revision_requested: 0, submitted: 1, under_review: 1, approved: 2, active: 2, completed: 3, evaluated: 4, closed: approvedLesson || !observed ? workflowStages.length : 5 };
    const stage = stageByStatus[iv.status];
    const directions = {
        draft: { title: 'Submit the draft for approval', owner: coordinator, instruction: 'Check the evidence, add an execution task, and enter your decision reason. Select Submit for approval when ready.', canAct: rights.transitions.includes('submitted'), action: decision, label: 'Go to submission' },
        revision_requested: { title: 'Address the reviewer’s requested changes', owner: `${proposer} or an administrator edits the draft`, instruction: 'Read the review reason below and save the changes. Then enter a decision reason, select Return to draft, and submit the updated version for independent review.', canAct: editAvailable || rights.transitions.includes('draft'), action: editAvailable ? onEdit : decision, label: editAvailable ? 'Start editing the revision' : 'Go to return decision' },
        submitted: { title: 'Begin independent review', owner: approvalOwner, instruction: 'Open this record in the approver’s account. Enter a review reason and select Begin review. Approval becomes available once review starts.', canAct: rights.transitions.includes('under_review'), action: decision, label: 'Go to review' },
        under_review: { title: 'Record an approval decision', owner: approvalOwner, instruction: 'Check the evidence, success metric and safeguards. Enter your rationale, then approve, request a revision, or reject.', canAct: rights.transitions.includes('approved'), action: decision, label: 'Go to approval decision' },
        approved: rights.current_approval ?
            { title: 'Launch the approved intervention', owner: coordinator, instruction: todayLaunch ? 'Enter a launch reason and select Activate intervention. Then confirm delivery tasks and record progress.' : `Launch on the approved start date, ${iv.start_date}.`, canAct: todayLaunch && rights.transitions.includes('active'), action: decision, label: 'Go to launch' } :
            { title: 'Request a fresh approval', owner: approvalOwner, instruction: 'This version has no recorded independent approval for launch. Request a revision so the proposer can return it to draft and resubmit.', canAct: rights.transitions.includes('revision_requested'), action: decision, label: 'Go to request revision' },
        active: { title: tasksPending ? 'Confirm delivery tasks' : 'Record completion', owner: coordinator, instruction: tasksPending ? 'Add at least one delivery task and confirm every task. Record a check-in and any change that could affect the evaluation.' : todayComplete ? 'Enter implementation fidelity, completion evidence and a decision reason. Select Confirm completed.' : `Confirm completion after the approved implementation window ends on ${iv.end_date}.`, canAct: rights.can_coordinate && (tasksPending || todayComplete), action: tasksPending ? tasks : decision, label: tasksPending ? 'Go to execution tasks' : 'Go to completion' },
        completed: { title: 'Run the planned evaluation', owner: 'Analyst, HR partner, or administrator', instruction: reviewDateReady ? 'Calculate the planned outcome and review the baseline, follow-up and limitations in Impact & learning.' : 'The evaluation opens on the approved review date, ' + iv.review_date + '.', canAct: rights.can_evaluate && reviewDateReady, action: onEvaluate, label: 'Evaluate this intervention' },
        evaluated: evaluation ?
            { title: 'Record the final disposition', owner: approvalOwner, instruction: evaluation.result.status === 'calculated' ? 'Review the evaluation, choose Continue, Adapt, Stop, or Inconclusive, and record your rationale.' : 'The comparison was withheld. Review why, choose Inconclusive, and record your rationale.', canAct: rights.transitions.includes('closed'), action: decision, label: 'Go to final decision' } :
            { title: 'Make the evaluation available for review', owner: 'Analyst, HR partner, or administrator with the full evaluation scope', instruction: rights.evaluation_access_limited ? 'Ask a reviewer with access to the evaluation teams to open the existing result.' : 'Run the planned evaluation to record the result before closing.', canAct: !rights.evaluation_access_limited && rights.can_evaluate && reviewDateReady, action: onEvaluate, label: 'Evaluate this intervention' },
        closed: { title: final?.disposition ? `Decision recorded: ${human(final.disposition)}` : 'Intervention closed', instruction: final?.disposition ? 'Read the decision and the observed outcome. Use the learning handoff below to carry the result into future decisions.' : 'This record is closed. The timeline shows any decision recorded for it.' },
        rejected: { title: 'Proposal rejected', instruction: 'This proposal ended at review. The reviewer’s reason is recorded below. A new proposal can use that feedback.' },
    };
    const next = directions[iv.status];
    if (!next)
        return null;
    const url = new URL('/sign-in', window.location.origin === 'null' ? 'http://localhost:8080' : window.location.origin);
    url.searchParams.set('intervention', iv.id);
    const lessonOwner = pendingLesson?.own ? 'A reviewer other than the lesson author' : 'A separate reviewer';
    const canShare = !!next.owner || iv.status === 'closed' && observed && !approvedLesson;
    return React.createElement("section", { className: "intervention-workflow", "aria-label": "Close the loop" },
        React.createElement("div", { className: "workflow-top" },
            React.createElement("h3", null, "Close the loop"),
            React.createElement(Badge, null, next.canAct ? 'Your next step' : next.owner ? 'Handoff' : 'Outcome')),
        stage !== undefined && React.createElement("ol", { className: "workflow-stages", "aria-label": "Intervention stages" }, workflowStages.map(([label], index) => React.createElement("li", { key: label, "aria-current": stage === index ? 'step' : undefined, "data-complete": index < stage }, label))),
        React.createElement("h4", null, next.title),
        next.owner && React.createElement("p", null,
            React.createElement("strong", null, "Who acts"),
            " ",
            next.owner),
        React.createElement("p", null, next.instruction),
        next.owner && !next.canAct && rights.is_proposer && ['submitted', 'under_review', 'evaluated'].includes(iv.status) && React.createElement("p", null, "You proposed this intervention. Use a separate authorized reviewer for the decision."),
        next.owner && !next.canAct && !rights.is_proposer && !rights.can_review && ['submitted', 'under_review', 'evaluated'].includes(iv.status) && React.createElement("p", null, "This account can read the record. An independent reviewer records the decision."),
        ['revision_requested', 'rejected'].includes(iv.status) && feedback && React.createElement("p", null,
            React.createElement("strong", null, feedback.actor_name ? 'Review reason from ' + feedback.actor_name : 'Review reason'),
            " ",
            feedback.reason),
        final && React.createElement("p", null,
            React.createElement("strong", null,
                "Final rationale",
                final.actor_name ? ' · ' + final.actor_name : ''),
            " ",
            final.reason),
        evaluation && React.createElement("div", { className: "workflow-outcome" },
            React.createElement("strong", null, observed ? 'Observed team outcome' : 'Comparison withheld'),
            React.createElement("p", null, observed ? React.createElement(React.Fragment, null,
                evaluationMetric(evaluation.result, b).label,
                " changed ",
                outcomeValue(evaluation.result.observed_change, evaluationMetric(evaluation.result, b).unit, true),
                " over the planned evaluation window. This is a descriptive result for the target team.") : (evaluation.result.interpretation ?? 'The available data did not support a comparison.')),
            React.createElement(Button, { secondary: true, onClick: () => openInterventionResult(evaluation.id) }, "Open evaluation in Impact & learning"),
            iv.status === 'closed' && observed && React.createElement("div", { className: "workflow-learning" },
                React.createElement("p", null,
                    React.createElement("strong", null, "Learning handoff"),
                    " ",
                    approvedLesson ? 'The independently approved lesson is ready to reuse.' : pendingLesson?.can_review ? 'You can review the lesson independently.' : pendingLesson ? `${lessonOwner} can review the submitted lesson.` : 'An analyst can write a lesson about delivery, the observed result and what remains uncertain.'),
                React.createElement(Button, { secondary: true, onClick: () => openInterventionResult(evaluation.id, !!(approvedLesson || pendingLesson)) }, approvedLesson ? 'Open approved learning' : pendingLesson ? 'Open lesson review' : rights.can_evaluate ? 'Open evaluation and capture a lesson' : 'Open supporting evaluation')),
            iv.status === 'closed' && !observed && React.createElement("p", null, "Use the recorded Inconclusive decision to explain what remains unknown. A reusable lesson requires a calculated evaluation.")),
        React.createElement("div", { className: "button-row" },
            next.canAct && next.action && React.createElement(Button, { onClick: next.action }, next.label),
            canShare && React.createElement(Button, { secondary: true, onClick: async () => {
                    try {
                        await navigator.clipboard.writeText(url.href);
                        toast('Handoff link copied. Share it with the person taking the next step.');
                    }
                    catch {
                        const input = document.getElementById('intervention-handoff-link');
                        const sharing = input?.closest('details');
                        if (sharing)
                            sharing.open = true;
                        jump('intervention-handoff-link');
                    }
                } }, "Copy handoff link")),
        canShare && React.createElement("details", null,
            React.createElement("summary", null, "Share the intervention"),
            React.createElement("label", null,
                "Link to this record",
                React.createElement("input", { id: "intervention-handoff-link", readOnly: true, value: url.href, onFocus: (event) => event.currentTarget.select() })),
            React.createElement("p", null, "Open the link in a separate browser profile and sign in with the account taking the next step.")),
        React.createElement("details", null,
            React.createElement("summary", null, "Who does what at each stage?"),
            React.createElement("ol", { className: "workflow-roles" }, workflowStages.map(([label, owner, instruction]) => React.createElement("li", { key: label },
                React.createElement("strong", null,
                    label,
                    " \u00B7 ",
                    owner),
                React.createElement("p", null, instruction))))));
}
function ActionTimeline({ detail }) {
    const iv = detail.intervention;
    const insight = detail.insight;
    const events = [
        ...(insight ? [{ id: insight.turn_id, created_at: insight.finding.observed_at ?? insight.created_at, title: 'Signal recorded', text: insight.finding.summary },
            { id: insight.id, created_at: insight.created_at, title: 'Evidence verified', text: insight.verification_note }] : []),
        { id: iv.id, created_at: iv.created_at, actor_name: detail.proposer_name, title: 'Draft saved', text: iv.problem },
        ...detail.decisions.map((x) => ({ ...x, title: x.disposition ? `Disposition: ${human(x.disposition)}` : decisionLabels[x.to_status], text: x.reason })),
        ...detail.progress.map((x) => ({ ...x, title: x.event_type === 'concurrent_event' ? 'Concurrent event' : 'Implementation check-in', text: x.event_type === 'concurrent_event' ? `${x.event_date} · ${x.note}` : `${x.fidelity}% fidelity · ${x.note}` })),
        ...detail.evaluations.map((x) => ({ ...x, title: x.status === 'inconclusive' ? 'Comparison withheld' : 'Evaluation recorded', text: null, evaluation_id: x.id })),
    ].sort((left, right) => left.created_at.localeCompare(right.created_at));
    return React.createElement("section", { className: "action-section", "aria-labelledby": "action-timeline" },
        React.createElement("h3", { id: "action-timeline", tabIndex: -1 }, "Action timeline"),
        React.createElement("ol", { className: "action-timeline" }, events.map((event) => React.createElement("li", { key: event.id },
            React.createElement("div", null,
                React.createElement("strong", null, event.title),
                event.actor_name && React.createElement("span", { className: "muted" },
                    " \u00B7 ",
                    event.actor_name),
                React.createElement(QuestionTime, { value: event.created_at })),
            event.text && React.createElement("p", null, event.text),
            event.evaluation_id && detail.evaluations.some((e) => e.id === event.evaluation_id) && React.createElement("button", { type: "button", className: "link", onClick: () => openInterventionResult(event.evaluation_id) }, "View evaluation")))));
}
function ConcurrentEventForm({ intervention }) {
    const [date, setDate] = React.useState(intervention.start_date), [note, setNote] = React.useState('');
    return React.createElement("details", { className: "action-section" },
        React.createElement("summary", null, "Record a concurrent event"),
        React.createElement("form", { className: "form-stack", onSubmit: (e) => {
                e.preventDefault();
                act(async () => { await post(`/interventions/${intervention.id}/progress`, { event_type: 'concurrent_event', event_date: date, note, fidelity: intervention.fidelity ?? 0 }); setNote(''); }, 'Concurrent event recorded.');
            } },
            React.createElement("label", null,
                "Event date",
                React.createElement("input", { type: "date", required: true, value: date, onChange: (e) => setDate(e.target.value) })),
            React.createElement("label", null,
                "What changed during the evaluation window?",
                React.createElement("textarea", { required: true, minLength: 10, maxLength: 2000, value: note, onChange: (e) => setNote(e.target.value), placeholder: "For example, a staffing change or a new system rollout." })),
            React.createElement(Button, { secondary: true, type: "submit" }, "Save concurrent event")));
}
const reviewMethods = {
    pre_post: { label: 'Before-and-after comparison', description: 'Compare the target team’s outcome across the scheduled baseline and follow-up quarters.' },
    difference_in_differences: { label: 'Difference-in-differences', description: 'Compare how the outcome changed in the target team with how it changed in the comparison teams.' },
    matched_comparison: { label: 'Matched comparison', description: 'Compare the target team with eligible peers matched on their baseline characteristics.' },
    interrupted_time_series: { label: 'Interrupted time series', description: 'Check whether the level or trend changed across repeated measurements before and after implementation.' },
};
function InterventionPlan({ intervention, b }) {
    const plan = intervention.evaluation_plan;
    const method = reviewMethods[plan.method];
    const costs = Object.entries(costLabels).flatMap(([key, label]) => {
        const amount = intervention.costs[key];
        return typeof amount === 'number' ? [{ label, amount }] : [];
    });
    const budget = (amount) => amount.toLocaleString(undefined, { style: 'currency', currency: 'USD' });
    const comparisonIds = ['matched_comparison', 'difference_in_differences'].includes(plan.method) ? plan.comparison_team_ids ?? [] : [];
    const comparisonNames = comparisonIds.flatMap(id => {
        const name = b.teams.find(team => team.id === id)?.name;
        return name ? [String(name)] : [];
    });
    return React.createElement("details", { className: "intervention-plan" },
        React.createElement("summary", null, "Costs, risks & evaluation plan"),
        React.createElement("section", { className: "plan-block", "aria-label": "Budget" },
            React.createElement("div", { className: "plan-heading" },
                React.createElement("h3", null, "Budget"),
                costs.length > 0 && React.createElement("strong", null,
                    budget(costs.reduce((sum, cost) => sum + cost.amount, 0)),
                    " total")),
            costs.length ? React.createElement("dl", { className: "budget-breakdown" }, costs.map(cost => React.createElement("div", { key: cost.label },
                React.createElement("dt", null, cost.label),
                React.createElement("dd", null, budget(cost.amount))))) : React.createElement("p", null, "Budget details are unavailable for this record.")),
        React.createElement("section", { className: "plan-block", "aria-label": "Risks and safeguards" },
            React.createElement("h3", null, "Risks and safeguards"),
            React.createElement("dl", { className: "plain-details" },
                React.createElement("dt", null, "Risks to monitor"),
                React.createElement("dd", null, intervention.risks || 'Risk details are unavailable for this record.'),
                React.createElement("dt", null, "Safeguards"),
                React.createElement("dd", null, intervention.safeguards || 'Safeguards are unavailable for this record.'))),
        React.createElement("section", { className: "plan-block", "aria-label": "Evaluation plan" },
            React.createElement("h3", null, "How the outcome will be reviewed"),
            React.createElement("dl", { className: "plain-details" },
                React.createElement("dt", null, "Success metric"),
                React.createElement("dd", null, b.metrics[plan.outcome]?.label ?? human(plan.outcome)),
                React.createElement("dt", null, "Review method"),
                React.createElement("dd", null,
                    method?.label ?? human(plan.method),
                    method && React.createElement("p", null, method.description)),
                React.createElement("dt", null, "Baseline quarters"),
                React.createElement("dd", null, plan.baseline_periods.join(', ')),
                React.createElement("dt", null, "Follow-up quarters"),
                React.createElement("dd", null, plan.followup_periods.join(', ')),
                React.createElement("dt", null, "Comparison teams"),
                React.createElement("dd", null,
                    comparisonIds.length ? comparisonNames.join(', ') || 'Team names are outside your access.'
                        : plan.method === 'matched_comparison' ? 'Eligible peers will be selected using baseline data.' : 'The plan compares the target team over time.',
                    comparisonNames.length > 0 && comparisonNames.length < comparisonIds.length && React.createElement("p", null, "Some comparison teams are outside your access.")),
                React.createElement("dt", null, "Assumptions to check"),
                React.createElement("dd", null, plan.assumptions))));
}
function Interventions({ b }) {
    const s = useStore(), list = useQuery('/interventions', s.refreshTick, workflowRefreshInterval), [status, setStatus] = React.useState('all'), [search, setSearch] = React.useState('');
    const [removing, setRemoving] = React.useState(null), [removed, setRemoved] = React.useState([]);
    const detail = useQuery(s.selectedIntervention ? '/interventions/' + s.selectedIntervention : null, s.refreshTick, workflowRefreshInterval);
    const rows = (list.data ?? []).filter(i => !removed.includes(i.id) && (status === 'all' || i.status === status) && inSelectedScope(b, s.context, i.team_id) && i.title.toLowerCase().includes(search.toLowerCase()));
    function select(i) { openIntervention(i.id); }
    async function removeDraft(draft) {
        if (removing || !window.confirm(`Delete the draft “${draft.title}” and its draft tasks?`))
            return;
        setRemoving(draft.id);
        try {
            await api(`/interventions/${encodeURIComponent(draft.id)}?version=${draft.version}`, { method: 'DELETE' });
            setRemoved(ids => [...ids, draft.id]);
            if (getState().selectedIntervention === draft.id)
                setState({ selectedIntervention: null });
            if (getState().context.intervention_id === draft.id)
                filters({ intervention_id: null });
            refresh();
            toast('Draft deleted.');
        }
        catch (error) {
            toast(error.message);
            list.reload();
        }
        finally {
            setRemoving(null);
        }
    }
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Accountability, from proposal to impact."),
                React.createElement("p", null, "Evidence-linked decisions, independent approvals and recorded execution.")),
            editorRoles.includes(b.user.role) && React.createElement(Button, { onClick: () => askQuestion('What intervention should we prioritize for this team?', true) },
                React.createElement(Icon, { name: "spark" }),
                " Suggest a new intervention")),
        (analystRoles.includes(b.user.role) || reviewerRoles.includes(b.user.role)) && React.createElement(VerifiedInsightRegister, { b: b, interventions: list.data ?? [] }),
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
                list.loading ? React.createElement(Loading, null) : list.error ? React.createElement(ErrorBox, { message: list.error }) : rows.length ? React.createElement("div", { className: "record-list" }, rows.map(i => React.createElement("div", { className: "portfolio-entry", key: i.id },
                    React.createElement("button", { type: "button", className: 'record ' + (s.selectedIntervention === i.id ? 'selected' : ''), onClick: () => select(i) },
                        React.createElement("div", null,
                            React.createElement("strong", null, i.title),
                            React.createElement("small", null,
                                b.teams.find(t => t.id === i.team_id)?.name,
                                " \u00B7 ",
                                i.owner),
                            React.createElement("small", { className: "portfolio-time" },
                                "Created ",
                                React.createElement(QuestionTime, { value: i.created_at }))),
                        React.createElement(Status, { value: i.status }),
                        React.createElement("span", null, money(Object.values(i.costs).reduce((a, v) => a + v, 0)))),
                    i.can_delete && React.createElement("button", { className: "remove-question remove-draft", type: "button", title: "Delete draft", "aria-label": `Delete draft: ${i.title}`, disabled: removing !== null, onClick: () => void removeDraft(i) },
                        React.createElement(Icon, { name: "close" }))))) : React.createElement(Empty, { title: "No interventions in this view" }, "Reset filters or ask for a new evidence-linked suggestion.")),
            React.createElement("div", null, detail.loading ? React.createElement(Loading, null) : detail.error ? React.createElement(ErrorBox, { message: detail.error }) : detail.data ? React.createElement(InterventionDetail, { key: detail.data.intervention.id + ':' + detail.data.intervention.version, detail: detail.data, b: b }) : React.createElement(Panel, { title: "Select an intervention" },
                React.createElement(Empty, { title: "The complete decision trail lives here." }, "Review its source evidence, evaluation plan, approval decisions, tasks and progress.")))));
}
function InterventionDetail({ detail, b }) {
    const iv = detail.intervention, rights = detail.workflow, editor = rights.can_coordinate, [reason, setReason] = React.useState(''), [fidelity, setFidelity] = React.useState(iv.fidelity ?? 0), [completion, setCompletion] = React.useState(''), [edit, setEdit] = React.useState(false), [task, setTask] = React.useState({ title: '', owner: iv.owner, due_date: iv.end_date }), [progress, setProgress] = React.useState(''), [disposition, setDisposition] = React.useState('');
    const evaluation = detail.latest_evaluation;
    const approval = [...detail.decisions].reverse().find((decision) => decision.to_status === 'approved');
    const final = detail.decisions.find((decision) => decision.to_status === 'closed');
    const decisionsForStage = ['draft', 'submitted', 'under_review', 'approved', 'active', 'completed', 'revision_requested', 'rejected', 'closed'];
    const available = decisionsForStage.filter(state => rights.transitions.includes(state));
    const reviewDateReady = b.organization.synthetic || !iv.review_date || rights.today >= iv.review_date;
    const canRunEvaluation = rights.can_evaluate && reviewDateReady && ['completed', 'evaluated'].includes(iv.status);
    function runEvaluation() {
        return act(async () => {
            const record = await post(`/interventions/${iv.id}/evaluate`);
            openInterventionResult(record.id);
        }, 'Evaluation review recorded.');
    }
    function decisionReady(state) {
        if (reason.trim().length < 10)
            return false;
        if (state === 'closed')
            return !!disposition;
        if (state === 'active')
            return rights.current_approval && (b.organization.synthetic || rights.today === iv.start_date);
        if (state === 'completed')
            return detail.tasks.length > 0 && detail.tasks.every((task) => task.done)
                && completion.trim().length >= 15 && fidelity >= 0 && fidelity <= 100 && (b.organization.synthetic || rights.today >= iv.end_date);
        return true;
    }
    async function transition(status) { await post(`/interventions/${iv.id}/transition`, { status, version: iv.version, reason, fidelity: status === 'completed' ? fidelity : null, completion_evidence: status === 'completed' ? completion : null, ...(status === 'closed' ? { disposition, evaluation_id: evaluation.id } : {}) }); }
    function askEvaluation() {
        const period = [...iv.evaluation_plan.followup_periods].sort().at(-1) ?? getState().context.period;
        filters({ period, team_ids: [iv.team_id], department_id: null, unit_id: null, intervention_id: iv.id });
        askQuestion('What did this intervention evaluation find?', true);
    }
    const fields = ['team_id', 'title', 'problem', 'mechanism', 'owner', 'start_date', 'end_date', 'review_date', 'safeguards', 'insight_id', 'costs', 'evidence_ids', 'evaluation_plan', 'risks'];
    return React.createElement(Panel, { title: iv.title, action: React.createElement(Status, { value: iv.status }) },
        b.organization.synthetic && React.createElement(Badge, null, "Fictional demonstration"),
        React.createElement(InterventionWorkflow, { detail: detail, b: b, onEdit: () => setEdit(true), onEvaluate: runEvaluation }),
        React.createElement("dl", { className: "document-facts intervention-facts" },
            React.createElement("div", null,
                React.createElement("dt", null, "Target group"),
                React.createElement("dd", null, b.teams.find(team => team.id === iv.team_id)?.name)),
            React.createElement("div", null,
                React.createElement("dt", null, "Owner"),
                React.createElement("dd", null, iv.owner)),
            React.createElement("div", null,
                React.createElement("dt", null, "Start date"),
                React.createElement("dd", null,
                    React.createElement(SourceDate, { value: iv.start_date }))),
            React.createElement("div", null,
                React.createElement("dt", null, "Implementation ends"),
                React.createElement("dd", null,
                    React.createElement(SourceDate, { value: iv.end_date }))),
            React.createElement("div", null,
                React.createElement("dt", null, "Review date"),
                React.createElement("dd", null,
                    React.createElement(SourceDate, { value: iv.review_date }))),
            React.createElement("div", null,
                React.createElement("dt", null, "Success metric"),
                React.createElement("dd", null, b.metrics[iv.evaluation_plan.outcome]?.label ?? human(iv.evaluation_plan.outcome))),
            approval && React.createElement("div", null,
                React.createElement("dt", null, "Approver"),
                React.createElement("dd", null, approval.actor_name ?? 'Account unavailable')),
            iv.status === 'closed' && React.createElement("div", null,
                React.createElement("dt", null, "Final disposition"),
                React.createElement("dd", null, final?.disposition ? human(final.disposition) : 'No disposition recorded'))),
        React.createElement("div", { className: "intervention-jumps" },
            React.createElement("a", { href: "#action-timeline" }, "Jump to action timeline"),
            evaluation && React.createElement(React.Fragment, null,
                React.createElement("button", { type: "button", className: "link", onClick: () => openInterventionResult(evaluation.id) }, "Open evaluation"),
                React.createElement("button", { type: "button", className: "link", onClick: askEvaluation }, "Ask ActionLoop about this evaluation"))),
        React.createElement("p", null, iv.problem),
        detail.insight && React.createElement("p", null,
            React.createElement("strong", null, "Linked verified insight"),
            " ",
            detail.insight.finding.question,
            " \u00B7 ",
            detail.insight.verification_note),
        React.createElement("p", null,
            React.createElement("strong", null, "Proposed mechanism: "),
            iv.mechanism),
        React.createElement("div", { className: "evidence-pills" }, iv.evidence_ids.map((id, i) => React.createElement("button", { key: id, onClick: () => openEvidence(id, detail.insight ? { analysis: detail.insight.finding.analysis, finding: detail.insight.finding } : undefined) },
            "Evidence ",
            i + 1))),
        React.createElement(InterventionPlan, { intervention: iv, b: b }),
        rights.can_edit && ['draft', 'revision_requested'].includes(iv.status) && React.createElement(Button, { secondary: true, onClick: () => setEdit(true) }, "Edit current draft"),
        edit && React.createElement(Modal, { title: "Edit intervention draft", wide: true, onClose: () => setEdit(false) },
            React.createElement(ProposalForm, { initial: Object.fromEntries(fields.map(k => [k, iv[k]])), b: b, onSave: async (p) => { await api(`/interventions/${iv.id}?version=${iv.version}`, { method: 'PUT', body: JSON.stringify(p) }); setEdit(false); refresh(); toast('Proposal updated with a new version.'); } })),
        available.length > 0 && React.createElement("div", { className: "action-section" },
            React.createElement("h3", { id: "intervention-decision", tabIndex: -1 }, "Next authorized decision"),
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
            iv.status === 'evaluated' && React.createElement("label", null,
                "Final disposition",
                React.createElement("select", { "aria-label": "Final disposition", value: disposition, onChange: (e) => setDisposition(e.target.value) },
                    React.createElement("option", { value: "" }, "Choose a disposition"),
                    (evaluation.result.status === 'calculated' ? dispositionChoices : ['inconclusive']).map(value => React.createElement("option", { key: value, value: value }, human(value))))),
            React.createElement("div", { className: "button-row" }, available.map(st => React.createElement(Button, { key: st, secondary: ['rejected', 'revision_requested'].includes(st), disabled: !decisionReady(st), onClick: () => act(() => transition(st), 'Decision recorded: ' + human(st)) }, { submitted: 'Submit for approval', under_review: 'Begin review', approved: 'Approve proposal', rejected: 'Reject proposal', revision_requested: 'Request revision', draft: 'Return to draft', active: 'Activate intervention', completed: 'Confirm completed', closed: 'Record final disposition' }[st]))),
            React.createElement("p", { className: "source-note" }, "The proposer cannot approve their own intervention. Stale versions and invalid transitions are rejected.")),
        canRunEvaluation && React.createElement(Button, { onClick: runEvaluation }, "Run planned evaluation"),
        React.createElement("div", { className: "action-section" },
            React.createElement("h3", { id: "intervention-tasks", tabIndex: -1 }, "Execution tasks"),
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
                editor && iv.status === 'active' && React.createElement(Button, { secondary: true, onClick: () => { const note = window.prompt('Record the execution confirmation (or explain reopening).'); if (note)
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
        editor && ['active', 'completed'].includes(iv.status) && React.createElement(ConcurrentEventForm, { intervention: iv }),
        React.createElement(ActionTimeline, { detail: detail }));
}
function EvaluationCoverage({ result }) {
    const coverage = result.coverage;
    const rows = coverage ? ['baseline', 'followup'].flatMap(phase => {
        const label = phase === 'baseline' ? 'Baseline' : result.followup_label ?? 'Follow-up';
        return ['treated', 'comparison'].filter(group => group === 'treated' || coverage[phase][group].planned > 0)
            .map(group => ({ phase: label, group: group === 'treated' ? 'Target team' : 'Comparison teams', ...coverage[phase][group] }));
    }) : [];
    return React.createElement("section", { className: "action-section", "aria-label": "Sample coverage and concurrent events" },
        React.createElement("h3", null, "Sample coverage"),
        rows.length ? React.createElement(React.Fragment, null,
            React.createElement("p", null, "Counts represent team-quarter observations. Protected cells and missing outcomes are excluded."),
            React.createElement(DataTable, { rows: rows, expanded: true, summary: "Team-quarter counts by window", columns: [{ key: 'phase', label: 'Window' }, { key: 'group', label: 'Group' }, { key: 'planned', label: 'Planned' }, { key: 'eligible', label: 'Eligible' }, { key: 'missing', label: 'Missing' }, { key: 'protected', label: 'Protected' }] }),
            result.excluded_incomplete_comparisons?.length > 0 && React.createElement("p", null,
                result.excluded_incomplete_comparisons.length,
                " comparison teams lacked a complete series and were excluded.")) : React.createElement("p", null, "Detailed coverage is unavailable for this historical record."),
        React.createElement("h3", null, "Concurrent events"),
        result.concurrent_events?.length ? React.createElement("ul", null, result.concurrent_events.map((event, index) => React.createElement("li", { key: index },
            React.createElement(SourceDate, { value: event.date }),
            " \u00B7 ",
            event.note)))
            : React.createElement("p", null, "No concurrent events were recorded in this evaluation."));
}
function outcomeValue(value, unit, change = false) {
    if (typeof value !== 'number' || !Number.isFinite(value))
        return 'Unavailable';
    const number = value.toLocaleString(undefined, { maximumFractionDigits: 2, signDisplay: change ? 'exceptZero' : 'auto' });
    if (unit === '%')
        return change ? `${number} percentage points` : `${number}%`;
    return `${number} ${unit === 'index' ? 'index points' : unit}`.trim();
}
function EvaluationComparison({ result, b }) {
    const ids = result.comparison_team_ids ?? [];
    const names = ids.flatMap(id => b.teams.find(team => team.id === id)?.name ?? []);
    const unit = evaluationMetric(result, b).unit;
    if (!ids.length && !result.model)
        return null;
    return React.createElement("details", { className: "intervention-plan" },
        React.createElement("summary", null, "Comparison and model details"),
        React.createElement("dl", { className: "plain-details" },
            ids.length > 0 && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Comparison teams"),
                React.createElement("dd", null, names.length ? names.join(', ') : `${ids.length} included`),
                React.createElement("dt", null, "Average at baseline"),
                React.createElement("dd", null, outcomeValue(result.comparison_baseline, unit)),
                React.createElement("dt", null, "Average at follow-up"),
                React.createElement("dd", null, outcomeValue(result.comparison_followup, unit))),
            result.model && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Estimated change in level"),
                React.createElement("dd", null, outcomeValue(result.model.level_change, unit, true)),
                React.createElement("dt", null, "Estimated change in trend per quarter"),
                React.createElement("dd", null, outcomeValue(result.model.slope_change, unit, true)))));
}
function Impact({ b }) {
    const s = useStore(), evaluations = useQuery('/evaluations', s.refreshTick, workflowRefreshInterval), lessons = useQuery('/lessons', s.refreshTick, workflowRefreshInterval);
    const [tab, setTab] = React.useState(s.learningEvaluation ? 'learning' : 'evaluation'), [lesson, setLesson] = React.useState('');
    const records = evaluations.data ?? [];
    const requested = records.find(e => e.id === s.selectedEvaluation);
    const rows = records.filter(e => e.id === s.selectedEvaluation || inSelectedScope(b, s.context, e.team_id));
    const setSelected = (id) => setState({ selectedEvaluation: id, learningEvaluation: null });
    const chosen = s.selectedEvaluation ? requested : s.context.intervention_id ? rows.find(e => e.intervention_id === s.context.intervention_id) : rows[0];
    const result = chosen?.result;
    const followupLabel = result?.followup_label ?? (result?.followup_periods?.some((p) => b.periods.some(row => row.id === p && row.start_date <= chosen?.intervention_end)) ? 'Observed during implementation or later' : 'Follow-up');
    const reviewed = (lessons.data ?? []).filter(l => s.learningEvaluation ? l.evaluation_id === s.learningEvaluation : rows.some(e => e.id === l.evaluation_id));
    React.useEffect(() => { if (s.learningEvaluation)
        setTab('learning'); }, [s.learningEvaluation]);
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Measure change. Challenge attribution."),
                React.createElement("p", null, "Observed outcomes, estimated effects and financial scenarios are deliberately kept separate.")),
            b.organization.synthetic && React.createElement(Badge, { tone: "amber" }, "Fictional demonstration outcomes")),
        React.createElement("div", { className: "tabs" }, [['evaluation', 'Evaluation results'], ['learning', 'Reviewed learning'], ['roi', 'Financial scenarios'], ['trials', 'Multi-team trials'], ['benefits', 'Finance reconciliation']].map(([id, label]) => React.createElement("button", { key: id, className: tab === id ? 'active' : '', onClick: () => { setState({ learningEvaluation: null }); setTab(id); } }, label))),
        tab === 'trials' && React.createElement(TrialWorkbench, { b: b }),
        " ",
        tab === 'benefits' && React.createElement(BenefitLedger, { b: b }),
        " ",
        tab === 'evaluation' && React.createElement(React.Fragment, null, evaluations.loading ? React.createElement(Loading, null) : evaluations.error ? React.createElement(ErrorBox, { message: evaluations.error }) : !chosen ? React.createElement(React.Fragment, null,
            React.createElement(Empty, { title: "No evaluation in this scope" }, s.selectedEvaluation ? 'The requested evaluation is unavailable to this account.' : 'Complete an approved intervention and run its evaluation from the intervention workspace.'),
            s.selectedEvaluation && React.createElement(Button, { secondary: true, onClick: () => setState({ selectedEvaluation: null, learningEvaluation: null }) }, "Return to evaluations in scope")) : React.createElement(React.Fragment, null,
            React.createElement(Panel, { title: "Evaluation record", headingId: "evaluation-evidence" },
                React.createElement("label", null,
                    "Choose an evaluated intervention",
                    React.createElement("select", { "aria-label": "Choose an evaluated intervention", value: chosen.id, onChange: (e) => setSelected(e.target.value) }, rows.map(e => React.createElement("option", { key: e.id, value: e.id },
                        e.title,
                        " \u00B7 ",
                        e.created_at.slice(0, 10),
                        " \u00B7 ",
                        e.id.slice(-6))))),
                React.createElement("div", { className: "detail-meta" },
                    React.createElement(Badge, { tone: "teal" }, reviewMethods[result.method ?? chosen.method]?.label ?? 'Planned evaluation'),
                    React.createElement("span", null,
                        "Team: ",
                        b.teams.find(team => team.id === chosen.team_id)?.name ?? 'Selected team'),
                    React.createElement("span", null,
                        "Outcome: ",
                        b.metrics[result.outcome]?.label ?? human(chosen.outcome)),
                    typeof result.fidelity === 'number' && React.createElement("span", null,
                        "Implementation fidelity: ",
                        fmt(result.fidelity),
                        "%")),
                result.status === 'calculated' ? React.createElement("div", { className: "metric-grid four" }, [['Baseline', result.treated_baseline], [followupLabel, result.treated_followup], ['Observed change', result.observed_change], ['Descriptive adjusted change', result.estimated_incremental_effect]].map(([label, value]) => React.createElement("div", { className: "metric-box", key: label },
                    React.createElement("span", null, label),
                    React.createElement("strong", null, outcomeValue(value, evaluationMetric(result, b).unit, label === 'Observed change' || label === 'Descriptive adjusted change'))))) : React.createElement("div", { className: "inline-note amber" },
                    React.createElement("strong", null, "Comparison withheld"),
                    React.createElement("p", null, result.interpretation ?? result.notice ?? 'Review the evidence before drawing a conclusion.')),
                React.createElement(SourceNote, null, "These observational comparisons describe change. Causal impact requires a credible design and evidence."),
                React.createElement("div", { className: "action-section" },
                    React.createElement("h3", null, "Review the decision"),
                    React.createElement("p", null, "The intervention record shows the next authorized step, the final disposition when recorded, and the learning handoff."),
                    React.createElement(Button, { secondary: true, onClick: () => openIntervention(chosen.intervention_id) }, "Open decision and handoff"))),
            React.createElement(Panel, { title: "Baseline, follow-up & comparison" },
                result.status === 'calculated' && React.createElement(LineChart, { data: result.trend ?? [], series: [{ key: 'treated', label: 'Target team', unit: b.metrics[result.outcome]?.unit }, { key: 'comparison', label: 'Comparison teams', unit: b.metrics[result.outcome]?.unit }], title: `${b.metrics[result.outcome]?.label ?? human(chosen.outcome)} by reporting quarter`, scope: b.teams.find(team => team.id === chosen.team_id)?.name ?? 'Selected team', sharedScale: true }),
                React.createElement(GrowthEvaluationDetails, { result: result }),
                React.createElement(EvaluationCoverage, { result: result }),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("div", null,
                        React.createElement("h3", null, "Design assumptions"),
                        React.createElement("p", null, result.assumptions),
                        React.createElement("p", null,
                            "Baseline: ",
                            result.baseline_periods?.join(', '),
                            React.createElement("br", null),
                            followupLabel,
                            ": ",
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
                result.status === 'calculated' && React.createElement(EvaluationComparison, { result: result, b: b }),
                " ",
                React.createElement(Button, { secondary: true, onClick: () => { openIntervention(chosen.intervention_id); } }, "Open intervention and execution evidence")),
            result.status === 'calculated' && analystRoles.includes(b.user.role) && React.createElement(Panel, { title: "Capture a lesson for independent review" },
                React.createElement("form", { className: "form-stack", onSubmit: (e) => { e.preventDefault(); act(async () => { await post('/lessons', { evaluation_id: chosen.id, text: lesson }); setLesson(''); setTab('learning'); }, 'Lesson submitted for independent review.'); } },
                    React.createElement("label", null,
                        "What was implemented, what changed, and what remains uncertain?",
                        React.createElement("textarea", { required: true, minLength: 30, maxLength: 3000, value: lesson, onChange: (e) => setLesson(e.target.value), placeholder: "Include implementation fidelity, limitations and how this should inform future decisions." })),
                    React.createElement(Button, { type: "submit" }, "Submit lesson for review"))))),
        tab === 'learning' && React.createElement(Panel, { title: "Organizational learning registry", action: React.createElement(Badge, null,
                reviewed.length,
                " visible records") },
            s.learningEvaluation && React.createElement("p", null,
                "Showing lessons linked to this evaluation. ",
                React.createElement("button", { type: "button", className: "link", onClick: () => setState({ learningEvaluation: null }) }, "Show all learning in scope")),
            lessons.loading ? React.createElement(Loading, null) : lessons.error ? React.createElement(ErrorBox, { message: lessons.error }) : reviewed.length ? reviewed.map(l => React.createElement("article", { className: "lesson", key: l.id },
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
    const s = useStore(), admin = ['org_admin', 'platform_admin'].includes(b.user.role), analyst = analystRoles.includes(b.user.role), reviewer = reviewerRoles.includes(b.user.role), [tab, setTab] = React.useState('knowledge');
    const tabs = [['knowledge', 'Knowledge registry'], ...(analyst || reviewer ? [['onboarding', 'Dataset onboarding']] : []), ...(analyst ? [['data', 'Data quality & ingestion']] : []), ...(admin ? [['settings', 'Administration'], ['sources', 'Source systems'], ['operations', 'Operations']] : []), ...(['org_admin', 'platform_admin', 'auditor'].includes(b.user.role) ? [['audit', 'Audit trail']] : [])];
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
        tab === 'onboarding' && React.createElement(DatasetOnboarding, { key: b.user.id, b: b, canUpload: analyst, canReview: reviewer }),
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
            hits && React.createElement(ApprovedGuidance, { passages: hits.results, retrieval: hits.retrieval, openDocument: openApprovedDocument }),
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
function ReleaseCoverage({ b, d }) {
    const quality = d.quality;
    const missing = Object.entries(quality.missing_values ?? {}).map(([key, count]) => ({ metric: b.metrics[key]?.label ?? human(key), count }));
    return React.createElement("details", null,
        React.createElement("summary", null, "Release coverage and missing data"),
        React.createElement("dl", { className: "plain-details" },
            React.createElement("dt", null, "Selected quarter"),
            React.createElement("dd", null,
                d.period,
                " \u00B7 ",
                quality.current_eligible_teams,
                " released teams \u00B7 ",
                quality.current_suppressed_teams,
                " protected teams"),
            React.createElement("dt", null, "Observation history under these filters"),
            React.createElement("dd", null,
                quality.total_authorized_rows,
                " authorized rows \u00B7 ",
                quality.released_rows,
                " released \u00B7 ",
                quality.suppressed_rows,
                " protected"),
            React.createElement("dt", null, "Privacy rule"),
            React.createElement("dd", null, quality.coverage_rule),
            quality.mixed_current_instruments && React.createElement(React.Fragment, null,
                React.createElement("dt", null, "Survey versions"),
                React.createElement("dd", null, "Teams in this quarter use multiple survey versions. Pooled engagement is withheld."))),
        missing.length > 0 && React.createElement(DataTable, { rows: missing, summary: "View missing values by metric", columns: [{ key: 'metric', label: 'Metric' }, { key: 'count', label: 'Released observations missing this value across the history' }] }));
}
function DataGovernance({ b, d }) {
    const s = useStore(), coverage = useQuery('/data/coverage', s.refreshTick), batches = useQuery('/data/batches', s.refreshTick), contract = useQuery('/data/contract'), [report, setReport] = React.useState(null), [period, setPeriod] = React.useState('2026-Q4');
    const admin = ['org_admin', 'platform_admin'].includes(b.user.role);
    const requirements = contract.data;
    return React.createElement(React.Fragment, null,
        React.createElement(Panel, { title: "Source coverage & quality" },
            React.createElement("p", { className: "inline-note amber" }, "The original project repository and historical datasets were not supplied. This installation contains a newly generated fixture\u2014not a recovered or validated version of the historical corpus."),
            coverage.loading ? React.createElement(Loading, null) : coverage.error ? React.createElement(ErrorBox, { message: coverage.error }) : coverage.data && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "metric-grid three" }, Object.entries(coverage.data.counts).map(([k, v]) => React.createElement("div", { className: "metric-box", key: k },
                    React.createElement("span", null, human(k)),
                    React.createElement("strong", null, Number(v).toLocaleString())))),
                React.createElement("p", null, coverage.data.privacy)),
            d?.quality && React.createElement(ReleaseCoverage, { b: b, d: d })),
        React.createElement(Panel, { title: "Stage and publish fictional team aggregates" },
            React.createElement("p", null, "Every row is accepted or rejected explicitly. A batch is published atomically only after every row validates; existing team-period records cannot be overwritten."),
            React.createElement("label", null,
                "Upload canonical CSV or Excel",
                React.createElement("input", { type: "file", accept: ".csv,.xlsx", onChange: (e) => { const file = e.target.files?.[0]; if (!file)
                        return; const form = new FormData(); form.append('file', file); act(async () => setReport(await api('/data/stage', { method: 'POST', body: form })), 'Ingestion validation completed; inspect the report before publication.'); } })),
            requirements && React.createElement("details", null,
                React.createElement("summary", null, "CSV requirements and survey instruments"),
                React.createElement("p", null,
                    "Upload up to ",
                    Number(requirements.maximum_rows).toLocaleString(),
                    " fictional team records. Every row must pass validation before publishing."),
                React.createElement(DataTable, { rows: requirements.columns.map((name) => ({ name, type: requirements.dimension_columns[name] ? `${requirements.dimension_columns[name]} score` : 'Team or operational data' })), summary: "View required CSV columns", columns: [{ key: 'name', label: 'CSV header' }, { key: 'type', label: 'What it contains' }] }),
                React.createElement(DataTable, { rows: b.instruments.map((i) => ({ name: i.name, version: i.version, scale: i.scale, dimensions: i.dimensions })), summary: "View survey versions and dimensions" }),
                React.createElement(Button, { secondary: true, onClick: () => { const blob = new Blob([requirements.columns.join(',') + '\n'], { type: 'text/csv' }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'actionloop-aggregate-template.csv'; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); } }, "Download blank CSV template")),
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
    React.createElement(Panel, { title: "Service and data status" }, ops.loading ? React.createElement(Loading, null) : ops.error ? React.createElement(ErrorBox, { message: ops.error }) : ops.data && React.createElement(React.Fragment, null,
        React.createElement("div", { className: "definition-grid" }, Object.entries(ops.data).filter(([k]) => k !== 'jobs').map(([k, v]) => React.createElement("div", { key: k },
            React.createElement("span", null, human(k)),
            React.createElement(ReadableValue, { value: v })))),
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
        ". To switch accounts, select Sign out, then sign in with the other account\u2019s email and password."),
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
const defaultAssistantShare = .4;
const minimumAssistantWidth = 340;
const minimumDashboardWidth = 480;
const dividerWidth = 12;
function WorkspaceDivider({ width, maximum, onResize, onReset }) {
    const drag = React.useRef(null);
    const [dragging, setDragging] = React.useState(false);
    return React.createElement("div", { className: "workspace-divider", role: "separator", tabIndex: 0, "aria-label": "Resize Ask ActionLoop", "aria-orientation": "vertical", "aria-controls": "workspace-assistant", "aria-valuemin": minimumAssistantWidth, "aria-valuemax": maximum, "aria-valuenow": width, "aria-valuetext": `${width} pixels wide`, "data-dragging": dragging, title: "Drag to resize. Double-click to reset.", onPointerDown: (event) => {
            if (event.button !== 0 || drag.current)
                return;
            event.currentTarget.focus({ preventScroll: true });
            event.currentTarget.setPointerCapture(event.pointerId);
            drag.current = { pointerId: event.pointerId, x: event.clientX, width };
            setDragging(true);
        }, onPointerMove: (event) => {
            const start = drag.current;
            if (start?.pointerId === event.pointerId)
                onResize(start.width + start.x - event.clientX);
        }, onLostPointerCapture: (event) => {
            if (drag.current?.pointerId === event.pointerId) {
                drag.current = null;
                setDragging(false);
            }
        }, onDoubleClick: onReset, onKeyDown: (event) => {
            const steps = { ArrowLeft: width + 24, ArrowRight: width - 24, Home: minimumAssistantWidth, End: maximum };
            if (!Object.hasOwn(steps, event.key))
                return;
            event.preventDefault();
            onResize(steps[event.key]);
        } },
        React.createElement("span", { "aria-hidden": "true" }));
}
function Workspace({ user, onLogout }) {
    const s = useStore(), bootstrap = useQuery('/bootstrap', s.refreshTick), d = useQuery(bootstrap.data ? '/dashboard?' + query(s.context) : null, s.refreshTick), notifications = useQuery('/notifications', s.refreshTick, workflowRefreshInterval), [profile, setProfile] = React.useState(false), [showNotifications, setShowNotifications] = React.useState(false);
    const initialized = React.useRef(false);
    React.useEffect(() => { if (bootstrap.data && !initialized.current) {
        initialized.current = true;
        filters({ period: bootstrap.data.default_period });
    } }, [bootstrap.data]);
    const [layout, setLayout] = React.useState('split'), [assistantShare, setAssistantShare] = React.useState(defaultAssistantShare), [workspaceWidth, setWorkspaceWidth] = React.useState(0);
    const [navigationFocus, setNavigationFocus] = React.useState(null);
    const workspaceBody = React.useRef(null), showAssistant = React.useRef(null);
    const ready = !!bootstrap.data && !bootstrap.error;
    React.useEffect(() => {
        const body = workspaceBody.current;
        if (!body)
            return;
        const observer = new ResizeObserver(() => setWorkspaceWidth(body.clientWidth));
        setWorkspaceWidth(body.clientWidth);
        observer.observe(body);
        return () => observer.disconnect();
    }, [ready]);
    React.useEffect(() => {
        const request = s.questionRequest;
        if (!request)
            return;
        const narrow = window.matchMedia('(max-width: 900px)').matches;
        if (narrow && ('dashboard' in request || 'draft' in request && request.draft)) {
            setLayout('assistant');
            return;
        }
        setLayout(current => current === 'dashboard' ? (narrow ? 'assistant' : 'split') : current);
    }, [s.questionRequest]);
    const maximum = Math.max(minimumAssistantWidth, workspaceWidth - minimumDashboardWidth - dividerWidth);
    const clampWidth = (width) => Math.round(Math.min(maximum, Math.max(minimumAssistantWidth, width)));
    const assistantWidth = clampWidth(workspaceWidth * assistantShare);
    function changeLayout(next) {
        setLayout(next);
        requestAnimationFrame(() => {
            const target = next === 'dashboard' ? showAssistant.current : document.querySelector('#workspace-assistant [data-layout-toggle]');
            target?.focus({ preventScroll: true });
        });
    }
    React.useEffect(() => {
        if (!navigationFocus)
            return;
        if (s.view !== navigationFocus.view) {
            setNavigationFocus(null);
            return;
        }
        if (layout === 'assistant')
            return;
        const destination = document.getElementById(navigationFocus.target);
        if (!destination && d.loading)
            return;
        const heading = destination ?? document.getElementById('workspace-heading');
        heading?.focus({ preventScroll: true });
        heading?.scrollIntoView({ block: 'start' });
        setNavigationFocus(null);
    }, [navigationFocus, s.view, layout, d.data, d.loading]);
    function navigateWorkspace(view, target) {
        setState({ view });
        if (layout === 'assistant')
            setLayout('split');
        setNavigationFocus({ view, target });
    }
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
    const nav = [['overview', 'Dashboard', 'chart'], ['teams', 'Teams', 'team'], ['growth', 'Growth', 'target'], ['interventions', 'Interventions', 'target'], ['feedback', 'Feedback', 'book'], ['analytics', 'Analytics', 'chart'], ['impact', 'Impact & learning', 'spark'], ['reporting', 'Reporting', 'book'], ['governance', 'Governance', 'shield']];
    return React.createElement("div", { className: "workspace", "data-layout": layout },
        React.createElement("header", { className: "topbar" },
            React.createElement(Brand, { compact: true }),
            React.createElement("nav", { "aria-label": "Main navigation" }, nav.map(([id, label, icon]) => React.createElement("button", { key: id, "aria-current": s.view === id ? 'page' : undefined, onClick: () => { setState({ view: id }); if (layout === 'assistant')
                    setLayout('split'); } },
                React.createElement(Icon, { name: icon }),
                React.createElement("span", null, label)))),
            React.createElement("div", { className: "topbar-actions" },
                layout === 'dashboard' && React.createElement("button", { ref: showAssistant, className: "show-assistant", type: "button", "aria-controls": "workspace-assistant", onClick: () => changeLayout(window.matchMedia('(max-width: 900px)').matches ? 'assistant' : 'split') },
                    React.createElement(Icon, { name: "spark" }),
                    "Show assistant"),
                React.createElement("button", { className: "icon-button", "aria-label": "Notifications", onClick: () => setShowNotifications(true) },
                    React.createElement(Icon, { name: "bell" }),
                    (notifications.data?.length ?? 0) > 0 && React.createElement("i", null)),
                React.createElement("button", { className: "avatar", "aria-label": "Your account", onClick: () => setProfile(true) }, user.name.split(' ').map(v => v[0]).slice(0, 2).join('')))),
        React.createElement("div", { className: "workspace-body", ref: workspaceBody, style: workspaceWidth ? { '--sidebar-width': `${assistantWidth}px` } : undefined },
            React.createElement("main", { id: "workspace-dashboard", className: "main-canvas", hidden: layout === 'assistant' },
                React.createElement("div", { className: "page-header" },
                    React.createElement("div", null,
                        React.createElement("span", { className: "eyebrow" },
                            b.organization.name,
                            " / ",
                            human(b.organization.sector ?? 'fictional organization')),
                        React.createElement("h1", { id: "workspace-heading", tabIndex: -1 }, s.view === 'overview' ? `Good morning, ${user.name.split(' ')[0]}` : titles[s.view]),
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
                s.result && s.result.visualization_plan.charts.length > 0 && React.createElement("div", { className: "ai-context-note" },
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
                    s.view === 'growth' && React.createElement(GrowthWorkspace, { b: b }),
                    " ",
                    s.view === 'reporting' && React.createElement(ReportingWorkspace, { b: b }),
                    " ",
                    s.view === 'governance' && React.createElement(Governance, { b: b, d: d.data })),
                React.createElement("footer", { className: "canvas-footer" },
                    React.createElement("span", null, "ActionLoop AI \u00B7 Evidence \u2192 Action \u2192 Learning"),
                    React.createElement("span", null, "No employee-level surveillance. No autonomous employment decisions."))),
            layout === 'split' && React.createElement(WorkspaceDivider, { width: assistantWidth, maximum: maximum, onResize: width => { if (workspaceWidth)
                    setAssistantShare(clampWidth(width) / workspaceWidth); }, onReset: () => setAssistantShare(defaultAssistantShare) }),
            React.createElement(AgentSidebar, { b: b, d: d.data, layout: layout, onLayoutChange: changeLayout, onNavigate: navigateWorkspace })),
        React.createElement(ProposalModal, { b: b }),
        React.createElement(EvidenceDrawer, { b: b }),
        profile && React.createElement(Profile, { b: b, onClose: () => setProfile(false), onLogout: onLogout }),
        " ",
        showNotifications && React.createElement(Modal, { title: "Workspace notifications", onClose: () => setShowNotifications(false) }, notifications.data?.length ? notifications.data.map(n => React.createElement("div", { className: "lesson", key: n.id },
            React.createElement("h3", null, n.title ?? human(n.kind ?? 'Workflow update')),
            React.createElement("p", null, n.message ?? n.text),
            React.createElement("small", null, n.created_at),
            n.entity_id && React.createElement(Button, { secondary: true, onClick: () => { setState({ view: 'interventions', selectedIntervention: n.entity_id }); setShowNotifications(false); } }, "Open intervention"))) : React.createElement(Empty, { title: "No notifications in your scope" }, "Approval and execution updates will appear here.")));
}
function App() {
    const [user, setUser] = React.useState(principal());
    const [screen, setScreen] = React.useState(window.location.pathname === '/sign-in' ? 'login' : 'landing');
    const [checking, setChecking] = React.useState(true);
    const signingOut = React.useRef(false);
    const s = useStore();
    React.useEffect(() => { let live = true; renew().then(ok => { if (live) {
        if (ok)
            setUser(principal());
        setChecking(false);
    } }); return () => { live = false; }; }, []);
    React.useEffect(() => {
        const id = new URLSearchParams(window.location.search).get('intervention');
        if (user && id && /^[A-Za-z0-9_-]{1,100}$/.test(id))
            openIntervention(id);
    }, [user?.id, user?.org_id]);
    React.useEffect(() => { if (!s.toast)
        return; const t = setTimeout(() => setState({ toast: null }), 8000); return () => clearTimeout(t); }, [s.toast]);
    function showScreen(next) {
        if (['http:', 'https:'].includes(window.location.protocol)) {
            const path = next === 'login' ? '/sign-in' : '/';
            window.history.replaceState(null, '', path + window.location.search);
        }
        setScreen(next);
    }
    async function logout() {
        if (signingOut.current)
            return;
        signingOut.current = true;
        try {
            await post('/auth/logout');
        }
        catch (err) {
            if (!(err instanceof APIError && err.status === 401)) {
                toast('Could not sign out. Try again.');
                return;
            }
        }
        finally {
            signingOut.current = false;
        }
        rememberLiveMode(null);
        clearSession();
        clearStore();
        setUser(null);
        showScreen('login');
    }
    return React.createElement(React.Fragment, null,
        checking ? React.createElement("div", { className: "app-loading" },
            React.createElement(Brand, { dark: true }),
            React.createElement(Loading, { label: "Opening your workspace\u2026" })) : user ? React.createElement(Workspace, { user: user, onLogout: logout }) : screen === 'login' ? React.createElement(Login, { onSuccess: u => { rememberLiveMode(null); clearStore(); setUser(u); }, onBack: () => showScreen('landing') }) : React.createElement(Landing, { onEnter: () => showScreen('login') }),
        " ",
        s.toast && React.createElement("div", { className: "toast", role: "status" },
            React.createElement("span", null, s.toast),
            React.createElement("button", { "aria-label": "Dismiss notification", onClick: () => setState({ toast: null }) }, "\u00D7")));
}
ReactDOM.createRoot(document.getElementById('root')).render(React.createElement(App, null));
//# sourceMappingURL=main.js.map