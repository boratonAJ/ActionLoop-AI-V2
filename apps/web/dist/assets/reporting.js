import { api, post, useQuery } from './api.js';
import { useStore, query, refresh, setState, filters } from './store.js';
const KIND_LABELS = { insight: 'Team insight & action review', progress: 'Action progress & accountability', outcome: 'Outcome evaluation & learning', executive: 'Executive performance summary' };
const WRITERS = ['platform_admin', 'org_admin', 'hr_partner', 'team_manager', 'people_analyst', 'executive'];
const ADMINS = ['platform_admin', 'org_admin'];
const reportHuman = (text) => text.replaceAll('_', ' ').replace(/^./, x => x.toUpperCase());
const reportDateTime = (value) => typeof value === 'string' && value ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '—';
const reportLocalISO = (value) => `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}T${String(value.getHours()).padStart(2, '0')}:${String(value.getMinutes()).padStart(2, '0')}`;
const reportNextHour = () => reportLocalISO(new Date(Date.now() + 60 * 60 * 1000));
const reportShortId = (value) => value.length > 12 ? value.slice(0, 8) + '…' : value;
const reportSafeId = (value) => value && /^[A-Za-z0-9_-]{1,100}$/.test(value) ? value : '';
function reportRequestId() { if (typeof crypto.randomUUID === 'function')
    return crypto.randomUUID(); const bytes = crypto.getRandomValues(new Uint8Array(16)); bytes[6] = (bytes[6] & 15) | 64; bytes[8] = (bytes[8] & 63) | 128; const hex = Array.from(bytes, v => v.toString(16).padStart(2, '0')).join(''); return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`; }
function ReportBadge({ value }) { return React.createElement("span", { className: 'report-status ' + (['delivered', 'acknowledged', 'approved'].includes(value) ? 'good' : ['failed', 'bounced', 'unknown', 'rejected'].includes(value) ? 'warning' : '') }, reportHuman(value)); }
function ReportNotice({ children, error = false }) { return React.createElement("div", { className: 'report-notice ' + (error ? 'error' : ''), role: error ? 'alert' : undefined }, children); }
function ReportSection({ title, subtitle, children, action }) { return React.createElement("section", { className: "panel report-panel" },
    React.createElement("div", { className: "report-section-heading" },
        React.createElement("div", null,
            React.createElement("h2", null, title),
            subtitle && React.createElement("p", null, subtitle)),
        action),
    children); }
function ReportErrorState({ error, reload }) { return React.createElement(ReportNotice, { error: true },
    React.createElement("strong", null, "Request could not be completed."),
    React.createElement("p", null, error),
    reload && React.createElement("button", { type: "button", className: "button secondary", onClick: reload }, "Retry")); }
function ReportBusy() { return React.createElement("p", { className: "report-loading", role: "status" },
    React.createElement("span", { className: "spinner" }),
    "Loading authorized reporting records\u2026"); }
function ReportEmpty({ children }) { return React.createElement("div", { className: "report-empty" }, children); }
function ReportKPI({ label, value, note, tone = '' }) { return React.createElement("article", { className: 'report-kpi ' + tone },
    React.createElement("span", null, label),
    React.createElement("strong", null, value ?? '—'),
    React.createElement("small", null, note)); }
function ReportRecipients({ items, value, onChange, loading = false }) { return React.createElement("fieldset", { className: "report-recipients" },
    React.createElement("legend", null, "Authorized recipients"),
    React.createElement("p", null, "Each recipient must have access to every team included in this report."),
    loading ? React.createElement(ReportBusy, null) : items.length ? items.map(person => React.createElement("label", { className: "report-recipient", key: person.id },
        React.createElement("input", { type: "checkbox", checked: value.includes(person.id), onChange: (event) => onChange(event.target.checked ? [...value, person.id] : value.filter(x => x !== person.id)) }),
        React.createElement("span", null,
            React.createElement("b", null, person.name),
            React.createElement("small", null,
                person.email,
                " \u00B7 ",
                reportHuman(person.role))))) : React.createElement(ReportEmpty, null, "No active recipient has access to this full scope. Select a smaller team scope above.")); }
export function ReportingWorkspace({ b }) {
    const state = useStore();
    const scopeQuery = query(state.context);
    const [tab, setTab] = React.useState('overview');
    const [selectedId, setSelectedId] = React.useState('');
    const [busy, setBusy] = React.useState(false), [error, setError] = React.useState(''), [notice, setNotice] = React.useState('');
    const [building, setBuilding] = React.useState(false);
    const linkHandled = React.useRef(false);
    const overview = useQuery('/reporting/overview?' + scopeQuery, state.refreshTick);
    const reports = useQuery('/reporting/reports?' + scopeQuery, state.refreshTick);
    const recipients = useQuery('/reporting/recipients?' + scopeQuery, state.refreshTick);
    const settings = useQuery('/reporting/status', state.refreshTick);
    const schedules = useQuery('/reporting/schedules', state.refreshTick);
    const detail = useQuery(selectedId ? '/reporting/reports/' + encodeURIComponent(selectedId) : null, state.refreshTick);
    const canWrite = WRITERS.includes(b.user.role);
    const allRecipients = recipients.data?.items ?? [];
    const scopedInterventions = useQuery('/interventions', state.refreshTick);
    const localPreview = settings.data?.provider === 'console' || settings.data?.mode === 'preview' || settings.data?.mode === 'console';
    const configDisabled = settings.data?.provider === 'disabled';
    React.useEffect(() => { if (linkHandled.current)
        return; linkHandled.current = true; const params = new URLSearchParams(window.location.search); const token = params.get('report_token'); const id = reportSafeId(params.get('report_id')); if (!id && !token)
        return; setTab('reports'); if (token) {
        setBusy(true);
        api('/reporting/link?token=' + encodeURIComponent(token)).then(value => { const resolved = reportSafeId(value.report_id ?? value.id ?? id); if (resolved)
            setSelectedId(resolved);
        else
            setError('The report link did not resolve to an authorized report.'); }).catch(e => setError(e.message)).finally(() => { setBusy(false); const clean = new URL(window.location.href); clean.searchParams.delete('report_token'); window.history.replaceState({}, '', clean.pathname + clean.search + clean.hash); });
    }
    else if (id)
        setSelectedId(id); }, []);
    // Poll only while a reviewed delivery is in flight. Polling is read-only.
    React.useEffect(() => { if (detail.data?.report.status !== 'queued' && !detail.data?.deliveries.some(d => ['queued', 'processing', 'retry'].includes(d.status)))
        return; const timer = window.setInterval(() => { detail.reload(); overview.reload(); reports.reload(); }, 5000); return () => window.clearInterval(timer); }, [detail.data?.report.id, detail.data?.report.status, detail.data?.deliveries.map(d => d.status).join(',')]);
    async function perform(fn, message) { if (busy)
        return; setBusy(true); setError(''); setNotice(''); try {
        const response = await fn();
        setNotice(message);
        refresh();
        return response;
    }
    catch (e) {
        setError(e.message);
    }
    finally {
        setBusy(false);
    } }
    function open(id) { setSelectedId(id); setTab('reports'); setError(''); setNotice(''); }
    const stats = overview.data;
    const contextName = state.context.team_ids.length === 1 ? b.teams.find(team => team.id === state.context.team_ids[0])?.name : state.context.department_id ? b.departments.find(d => d.id === state.context.department_id)?.name : state.context.unit_id ? b.units.find(u => u.id === state.context.unit_id)?.name : 'All authorized teams';
    return React.createElement("div", { className: "reporting-workspace", "data-testid": "reporting-workspace" },
        React.createElement("div", { className: "report-intro" },
            React.createElement("div", null,
                React.createElement("span", { className: "eyebrow" }, "COMMUNICATE \u00B7 FOLLOW THROUGH \u00B7 MEASURE"),
                React.createElement("h2", null, "Management reporting & accountability"),
                React.createElement("p", null, "Connect a manager\u2019s briefing to the evidence, actions taken, and subsequent outcomes.")),
            canWrite && React.createElement("button", { type: "button", className: "button", "data-testid": "create-report", onClick: () => { setBuilding(x => !x); setTab('reports'); setError(''); setNotice(''); } }, building ? 'Close report builder' : '+ Create report')),
        React.createElement("div", { className: "report-trust-strip" },
            React.createElement("span", null,
                React.createElement("i", null),
                " ",
                localPreview ? 'Preview delivery mode · no external email' : configDisabled ? 'Email delivery disabled' : settings.data?.live_enabled ? 'Live delivery configured · reviewed reports only' : 'Live delivery not enabled'),
            React.createElement("span", null,
                state.context.period,
                " \u00B7 ",
                contextName)),
        React.createElement("nav", { className: "report-tabs", "aria-label": "Management reporting sections" }, [['overview', 'Accountability'], ['reports', 'Reports & review'], ['schedules', 'Schedules & triggers'], ['delivery', 'Email settings']].map(([id, label]) => React.createElement("button", { type: "button", "aria-current": tab === id ? 'page' : undefined, className: tab === id ? 'active' : '', key: id, onClick: () => setTab(id) }, label))),
        error && React.createElement(ReportErrorState, { error: error }),
        " ",
        notice && React.createElement("div", { className: "report-success", role: "status" }, notice),
        tab === 'overview' && React.createElement(React.Fragment, null,
            overview.loading && !stats ? React.createElement(ReportBusy, null) : overview.error ? React.createElement(ReportErrorState, { error: overview.error, reload: overview.reload }) : stats && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "report-kpis" },
                    React.createElement(ReportKPI, { label: "Recipient acknowledgments", value: stats.communication.acknowledged, note: "Explicit authenticated responses" }),
                    React.createElement(ReportKPI, { label: "Actions completed", value: stats.actions.completed, note: `${stats.actions.total} intervention records in scope`, tone: "teal" }),
                    React.createElement(ReportKPI, { label: "Overdue tasks", value: stats.actions.overdue_tasks, note: "Assigned tasks still incomplete", tone: "amber" }),
                    React.createElement(ReportKPI, { label: "Outcome evaluations", value: stats.outcomes.evaluations, note: "Review methods and limitations" })),
                React.createElement("p", { className: "source-note" },
                    stats.metric_time_basis ?? 'Business KPIs use the selected quarter. Action and evaluation counts reflect current workflow records.',
                    stats.workflow_as_of ? ' Updated ' + reportDateTime(stats.workflow_as_of) + '.' : ''),
                React.createElement("div", { className: "report-grid-two" },
                    React.createElement(ReportSection, { title: "Communication & response", subtitle: "Delivery and acknowledgment remain separate from action and impact." },
                        React.createElement("div", { className: "report-stat-grid" }, [['Reports created', stats.communication.reports], ['Awaiting review', stats.pending_decisions], ['Approved', stats.communication.approved], ['Queued', stats.communication.queued], ['Provider accepted', stats.communication.accepted], ['Confirmed delivery', stats.communication.delivered], ['Previewed locally', stats.communication.simulated], ['Failed transmission', stats.communication.failed], ['Blocked safety checks', stats.communication.blocked], ['Bounced', stats.communication.bounced], ['Complaints', stats.communication.complained], ['Acceptance unknown', stats.communication.unknown]].map(([label, value]) => React.createElement("div", { key: String(label) },
                            React.createElement("span", null, label),
                            React.createElement("b", null, value ?? 0))))),
                    React.createElement(ReportSection, { title: "Execution & measurement", subtitle: "Evidence comes from the intervention and evaluation records." },
                        React.createElement("div", { className: "report-stat-grid" },
                            React.createElement("div", null,
                                React.createElement("span", null, "Active interventions"),
                                React.createElement("b", null, stats.actions.active)),
                            React.createElement("div", null,
                                React.createElement("span", null, "Completed tasks"),
                                React.createElement("b", null,
                                    stats.actions.tasks_completed,
                                    " / ",
                                    stats.actions.task_count)),
                            React.createElement("div", null,
                                React.createElement("span", null, "Completed interventions"),
                                React.createElement("b", null,
                                    stats.actions.completed,
                                    " / ",
                                    stats.actions.total)),
                            React.createElement("div", null,
                                React.createElement("span", null, "Calculated evaluations"),
                                React.createElement("b", null, stats.outcomes.calculated ?? stats.outcomes.evaluations)),
                            React.createElement("div", null,
                                React.createElement("span", null, "Inconclusive evaluations"),
                                React.createElement("b", null, stats.outcomes.inconclusive ?? 0)),
                            React.createElement("div", null,
                                React.createElement("span", null, "Growth evaluations"),
                                React.createElement("b", null, stats.outcomes.growth_evaluations ?? 0))),
                        React.createElement(ReportNotice, null, stats.outcomes.notice || 'Email delivery and report acknowledgment do not establish implementation or attributable impact.'),
                        React.createElement("button", { type: "button", className: "button secondary", onClick: () => setState({ view: 'interventions' }) }, "Open action tracking"))),
                React.createElement(ReportSection, { title: "Recent management reports", subtitle: "An immutable evidence snapshot is retained with each reviewed version.", action: React.createElement("button", { type: "button", className: "link", onClick: () => setTab('reports') }, "View reports \u2192") },
                    React.createElement(ReportList, { reports: (reports.data?.items ?? []).slice(0, 6), selectedId: selectedId, b: b, onOpen: open }))),
            React.createElement(ReportNotice, null,
                React.createElement("strong", null, "Three different records:"),
                " a delivery receipt records communication; a confirmed task records an action; an outcome evaluation records measured changes and the method used to interpret them.")),
        tab === 'reports' && React.createElement(React.Fragment, null,
            building && canWrite && React.createElement(ReportBuilder, { b: b, context: state.context, recipients: allRecipients, recipientsLoading: recipients.loading, recipientsError: recipients.error, interventions: scopedInterventions.data ?? [], busy: busy, onSave: async (payload) => { const value = await perform(() => post('/reporting/reports', payload), 'Draft created. A separate authorized reviewer must approve it before delivery.'); if (value) {
                    setBuilding(false);
                    open(value.report?.id ?? value.id);
                } } }),
            React.createElement("div", { className: 'report-review-layout ' + (selectedId ? 'has-selection' : '') },
                React.createElement(ReportSection, { title: "Report register", subtitle: "Filtered to the current authorized dashboard scope.", action: React.createElement("button", { type: "button", className: "link", onClick: () => { reports.reload(); detail.reload(); overview.reload(); } }, "Refresh") }, reports.loading && !reports.data ? React.createElement(ReportBusy, null) : reports.error ? React.createElement(ReportErrorState, { error: reports.error, reload: reports.reload }) : React.createElement(ReportList, { reports: reports.data?.items ?? [], selectedId: selectedId, b: b, onOpen: open })),
                selectedId && React.createElement(ReportSection, { title: "Report review", subtitle: "Review the frozen evidence and intended recipients before sending.", action: React.createElement("button", { type: "button", className: "link", onClick: () => setSelectedId('') }, "Close") }, detail.loading && !detail.data ? React.createElement(ReportBusy, null) : detail.error ? React.createElement(ReportErrorState, { error: detail.error, reload: detail.reload }) : detail.data && React.createElement(ReportReview, { key: detail.data.report.id + ':' + detail.data.report.version, value: detail.data, b: b, busy: busy, settings: settings.data, perform: perform })))),
        tab === 'schedules' && React.createElement(Schedules, { b: b, context: state.context, recipients: allRecipients, recipientsLoading: recipients.loading, items: schedules.data?.items ?? [], loading: schedules.loading, error: schedules.error, busy: busy, perform: perform, interventions: scopedInterventions.data ?? [], canWrite: canWrite }),
        tab === 'delivery' && React.createElement(EmailConfiguration, { value: settings.data, loading: settings.loading, error: settings.error, isAdmin: ADMINS.includes(b.user.role), onRefresh: settings.reload }));
}
function ReportList({ reports, selectedId, b, onOpen }) { return reports.length ? React.createElement("div", { className: "report-list" }, reports.map(report => React.createElement("button", { type: "button", key: report.id, className: 'report-list-item ' + (selectedId === report.id ? 'selected' : ''), onClick: () => onOpen(report.id), "aria-pressed": selectedId === report.id },
    React.createElement("span", { className: "report-list-top" },
        React.createElement("b", null, report.subject),
        React.createElement(ReportBadge, { value: report.status })),
    React.createElement("span", { className: "report-list-context" },
        KIND_LABELS[report.kind] ?? reportHuman(report.kind),
        " \u00B7 ",
        report.period),
    React.createElement("span", { className: "report-list-meta" },
        report.team_ids?.length === 1 ? b.teams.find(t => t.id === report.team_ids[0])?.name ?? 'Authorized team' : `${report.team_ids?.length ?? 0} teams`,
        " \u00B7 ",
        report.recipient_ids?.length ?? 0,
        " recipient(s) \u00B7 v",
        report.version),
    React.createElement("span", { className: "report-list-date" },
        reportDateTime(report.created_at),
        report.acknowledged_count ? ` · ${report.acknowledged_count} acknowledged` : '')))) : React.createElement(ReportEmpty, null, "No reports in this view yet. Create a draft from the selected dashboard evidence."); }
function ReportBuilder({ b, context, recipients, recipientsLoading, recipientsError, interventions, busy, onSave }) {
    const [kind, setKind] = React.useState('insight'), [chosen, setChosen] = React.useState([]), [interventionId, setInterventionId] = React.useState(context.intervention_id ?? ''), [note, setNote] = React.useState('');
    const targetTeams = context.team_ids.length ? context.team_ids : b.teams.filter(t => (!context.department_id || t.department_id === context.department_id) && (!context.unit_id || b.departments.find(d => d.id === t.department_id)?.unit_id === context.unit_id)).map(t => t.id);
    const eligible = interventions.filter(iv => targetTeams.includes(iv.team_id));
    React.useEffect(() => { if (interventionId && !eligible.some(iv => iv.id === interventionId))
        setInterventionId(''); }, [eligible.map(iv => iv.id).join('|'), interventionId]);
    const recipientKey = recipients.map(r => r.id).join('|');
    React.useEffect(() => setChosen(ids => ids.filter(id => recipients.some(r => r.id === id))), [recipientKey]);
    const idempotencyKey = React.useRef(reportRequestId());
    return React.createElement(ReportSection, { title: "Create an evidence-linked report", subtitle: "The server calculates the briefing from the current published evidence; it does not use email as proof of impact." },
        React.createElement("form", { className: "report-form", onSubmit: async (event) => { event.preventDefault(); await onSave({ kind, context, recipient_ids: chosen, intervention_id: interventionId || null, manager_note: note, idempotency_key: idempotencyKey.current }); } },
            React.createElement("div", { className: "report-grid-two" },
                React.createElement("label", null,
                    "Report type",
                    React.createElement("select", { value: kind, onChange: (e) => setKind(e.target.value) }, Object.entries(KIND_LABELS).map(([id, label]) => React.createElement("option", { key: id, value: id }, label)))),
                React.createElement("label", null,
                    "Reporting scope",
                    React.createElement("input", { readOnly: true, value: `${context.period} · ${targetTeams.length} authorized team${targetTeams.length === 1 ? '' : 's'}` }),
                    React.createElement("small", null, "Change the quarter or organizational filters above to adjust this scope."))),
            React.createElement("label", null,
                "Linked intervention ",
                React.createElement("span", { className: "muted" }, "(optional)"),
                React.createElement("select", { value: interventionId, onChange: (e) => setInterventionId(e.target.value) },
                    React.createElement("option", { value: "" }, "All eligible interventions in this scope"),
                    eligible.map(iv => React.createElement("option", { key: iv.id, value: iv.id },
                        iv.title,
                        " \u00B7 ",
                        reportHuman(iv.status))))),
            recipientsError ? React.createElement(ReportErrorState, { error: recipientsError }) : React.createElement(ReportRecipients, { items: recipients, value: chosen, onChange: setChosen, loading: recipientsLoading }),
            React.createElement("label", null,
                "Manager\u2019s context or requested response",
                React.createElement("textarea", { maxLength: 2000, rows: 3, value: note, placeholder: "Explain the decision requested, relevant operational context, and when a response is needed.", onChange: (e) => setNote(e.target.value) }),
                React.createElement("small", null, "Exclude individual employee details and confidential raw comments.")),
            React.createElement("div", { className: "report-form-footer" },
                React.createElement("span", null,
                    chosen.length,
                    " of 20 allowed recipients selected \u00B7 independent review required"),
                React.createElement("button", { className: "button", type: "submit", disabled: busy || !chosen.length || chosen.length > 20 || recipientsLoading }, busy ? 'Creating draft…' : 'Create draft & preview'))));
}
function ReportReview({ value, b, busy, settings, perform }) {
    const r = value.report;
    const [subject, setSubject] = React.useState(r.subject), [managerNote, setManagerNote] = React.useState(r.manager_note ?? ''), [reason, setReason] = React.useState(''), [sendLater, setSendLater] = React.useState(false), [sendAt, setSendAt] = React.useState(reportNextHour), [ackNote, setAckNote] = React.useState(''), [editing, setEditing] = React.useState(false);
    const perms = value.permissions;
    const isPreview = settings?.provider === 'console' || settings?.mode === 'preview' || settings?.mode === 'console';
    const teamNames = (r.team_ids ?? []).map(id => b.teams.find(t => t.id === id)?.name ?? 'Authorized team');
    const pendingEdit = subject !== r.subject || managerNote !== (r.manager_note ?? '');
    async function action(name, body, message) { return perform(() => post('/reporting/reports/' + r.id + '/' + name, { expected_version: r.version, ...body }), message); }
    async function queue() {
        let send_at;
        if (sendLater) {
            const parsed = new Date(sendAt);
            if (!Number.isFinite(parsed.getTime()) || parsed.getTime() <= Date.now()) {
                await perform(() => Promise.reject(new Error('Choose a valid future delivery time.')), '');
                return;
            }
            send_at = parsed.toISOString();
        }
        const names = value.recipients.map(p => `${p.name} <${p.email}>`).join('\n');
        if (!window.confirm(`${isPreview ? 'Create local delivery previews' : 'Queue email delivery'} for this approved report?\n\n${names}\n\n${send_at ? 'Delivery scheduled for ' + reportDateTime(send_at) : 'Process as soon as the worker is available.'}\nNo intervention is approved or completed by this action.`))
            return;
        await action('queue', { reason, send_at }, isPreview ? 'Delivery preview queued. No external email will be sent.' : 'Approved report queued. Provider acceptance and delivery will be tracked separately.');
    }
    function openIntervention() { if (!r.intervention_id)
        return; filters({ intervention_id: r.intervention_id, team_ids: r.team_ids, period: r.period }); setState({ view: 'interventions', selectedIntervention: r.intervention_id }); }
    return React.createElement("div", { className: "report-detail", "data-testid": "report-detail" },
        React.createElement("div", { className: "report-detail-head" },
            React.createElement(ReportBadge, { value: r.status }),
            React.createElement("span", null,
                "Version ",
                r.version,
                " \u00B7 ",
                r.period),
            React.createElement("span", { title: r.id },
                "Report ",
                reportShortId(r.id))),
        React.createElement("h3", null, r.subject),
        React.createElement("p", { className: "report-scope-label" }, teamNames.join(' · ')),
        React.createElement("div", { className: "report-addresses" },
            React.createElement("span", null, "To"),
            React.createElement("div", null, value.recipients.map(p => React.createElement("p", { key: p.id },
                React.createElement("b", null, p.name),
                " ",
                React.createElement("small", null, p.email))))),
        React.createElement("dl", { className: "report-detail-meta" },
            React.createElement("div", null,
                React.createElement("dt", null, "Created"),
                React.createElement("dd", null, reportDateTime(r.created_at))),
            React.createElement("div", null,
                React.createElement("dt", null, "Delivery time"),
                React.createElement("dd", null, r.scheduled_at ? reportDateTime(r.scheduled_at) : 'Not scheduled')),
            React.createElement("div", null,
                React.createElement("dt", null, "Independent reviewer"),
                React.createElement("dd", null, r.reviewer_id ? (r.reviewer_id === b.user.id ? 'You' : reportShortId(r.reviewer_id)) : 'Awaiting review')),
            React.createElement("div", null,
                React.createElement("dt", null, "Evidence context"),
                React.createElement("dd", null,
                    r.period,
                    " \u00B7 frozen report snapshot"))),
        !!value.snapshot.growth?.measures?.length && React.createElement(ReportSection, { title: "Growth outcomes in this briefing", subtitle: "Frozen native-scale measurements; task completion remains separate." },
            React.createElement("div", { className: "report-grid-two" }, value.snapshot.growth.measures.map((entry) => React.createElement("div", { className: "report-notice", key: entry.measure.id },
                React.createElement("h4", null, entry.measure.label ?? entry.measure.name ?? entry.measure.id),
                React.createElement("p", null,
                    React.createElement("strong", null,
                        Number(entry.current.value).toFixed(2),
                        " ",
                        entry.current.unit)),
                React.createElement("p", null,
                    "Change: ",
                    entry.change == null ? 'Unavailable' : Number(entry.change).toFixed(2),
                    " \u00B7 Valid responses: ",
                    entry.current.valid_n,
                    " \u00B7 Released teams: ",
                    entry.current.released_teams),
                React.createElement("small", null,
                    entry.current.start_date ?? entry.current.period,
                    " \u2014 ",
                    entry.current.end_date ?? entry.current.period),
                React.createElement("p", null,
                    "Definition ",
                    entry.measure.definition_version ?? entry.measure.version ?? '1',
                    " \u00B7 ",
                    entry.data_classification))))),
        !!value.snapshot.growth?.unavailable_measures?.length && React.createElement(ReportNotice, null,
            React.createElement("strong", null, "Growth measurements still needed"),
            React.createElement("ul", null, value.snapshot.growth.unavailable_measures.map((entry) => React.createElement("li", { key: entry.measure_id },
                entry.label,
                ": ",
                String(entry.status).replaceAll('_', ' '),
                ". ",
                entry.reason))),
            React.createElement("p", null, "Unavailable values are not zero and do not establish that growth failed or improved.")),
        React.createElement("div", { className: "report-preview" },
            React.createElement("div", { className: "report-preview-heading" },
                React.createElement("span", null, "EMAIL PREVIEW"),
                React.createElement("span", null, "Plain-text content \u00B7 same evidence as the HTML email")),
            React.createElement("pre", null, value.preview.text)),
        (value.snapshot.evidence_ids ?? []).filter((id) => id.startsWith('ev_report_')).map((id) => React.createElement("button", { key: id, type: "button", className: "button secondary", disabled: busy, onClick: () => perform(async () => { const evidence = await api('/evidence/' + encodeURIComponent(id)); setState({ evidence: { kind: 'metric', ...evidence } }); }, 'Supporting evidence opened.') }, "Open supporting evidence")),
        React.createElement("details", { className: "report-evidence" },
            React.createElement("summary", null, "Inspect evidence snapshot & provenance"),
            React.createElement("p", null, "The report keeps its original snapshot. Later dashboard changes do not silently alter approved content."),
            React.createElement("pre", null, JSON.stringify(value.snapshot, null, 2))),
        perms.edit && React.createElement("div", { className: "report-edit" },
            React.createElement("button", { type: "button", className: "link", onClick: () => setEditing(x => !x) }, editing ? 'Close draft editor' : 'Edit subject & manager’s note'),
            editing && React.createElement("form", { className: "report-form", onSubmit: (e) => { e.preventDefault(); perform(() => api('/reporting/reports/' + r.id, { method: 'PATCH', body: JSON.stringify({ expected_version: r.version, subject, manager_note: managerNote }) }), 'Draft saved. Review applies to this new version.'); } },
                React.createElement("label", null,
                    "Email subject",
                    React.createElement("input", { required: true, minLength: 6, maxLength: 200, value: subject, onChange: (e) => setSubject(e.target.value) })),
                React.createElement("label", null,
                    "Manager\u2019s note",
                    React.createElement("textarea", { rows: 4, maxLength: 2000, value: managerNote, onChange: (e) => setManagerNote(e.target.value) })),
                React.createElement("button", { className: "button secondary", type: "submit", disabled: busy || !pendingEdit }, "Save draft changes"))),
        (perms.approve || perms.queue || perms.cancel) && React.createElement("div", { className: "report-approval-controls" },
            React.createElement("label", null,
                "Review / delivery decision note",
                React.createElement("textarea", { rows: 2, minLength: 10, maxLength: 1000, value: reason, placeholder: "Record the evidence and recipient-scope checks supporting this decision.", onChange: (e) => setReason(e.target.value) })),
            perms.queue && React.createElement(React.Fragment, null,
                React.createElement("label", { className: "report-checkbox" },
                    React.createElement("input", { type: "checkbox", checked: sendLater, onChange: (e) => setSendLater(e.target.checked) }),
                    React.createElement("span", null, "Schedule delivery for later")),
                sendLater && React.createElement("label", null,
                    "Delivery time ",
                    React.createElement("span", { className: "muted" }, "(your browser\u2019s local time)"),
                    React.createElement("input", { type: "datetime-local", value: sendAt, onChange: (e) => setSendAt(e.target.value) }))),
            React.createElement("div", { className: "report-actions" },
                perms.approve && React.createElement("button", { type: "button", className: "button", "data-testid": "approve-report", disabled: busy || reason.trim().length < 10 || pendingEdit, onClick: () => action('approve', { reason }, 'Report approved by an independent reviewer. Delivery remains a separate action.') }, "Approve this version"),
                perms.queue && React.createElement("button", { type: "button", className: "button", "data-testid": "queue-report", disabled: busy || reason.trim().length < 10 || !settings?.send_ready || pendingEdit, onClick: queue }, isPreview ? 'Queue delivery preview' : sendLater ? 'Schedule approved email' : 'Queue approved email'),
                perms.cancel && React.createElement("button", { type: "button", className: "button secondary", disabled: busy || reason.trim().length < 10, onClick: () => { if (window.confirm('Cancel future delivery of this report? Already accepted messages cannot be recalled.'))
                        action('cancel', { reason }, 'Unsent report deliveries cancelled. Accepted messages remain in the history.'); } }, "Cancel unsent delivery")),
            perms.queue && !settings?.send_ready && React.createElement(ReportNotice, null, "Delivery is not ready. Ask an administrator to review the separate email settings file.")),
        r.status === 'draft' && !perms.approve && React.createElement(ReportNotice, null, r.author_id === b.user.id ? 'You created this draft. A different authorized reviewer must approve it.' : 'Your account can read this report but cannot approve it.'),
        perms.acknowledge && React.createElement("div", { className: "report-acknowledge" },
            React.createElement("h4", null, "Acknowledge this briefing"),
            React.createElement("p", null, "Acknowledgment records that you reviewed the report. Record actual work separately in the intervention workspace."),
            React.createElement("label", null,
                "Response or follow-up context ",
                React.createElement("span", { className: "muted" }, "(optional)"),
                React.createElement("textarea", { maxLength: 1000, rows: 2, value: ackNote, onChange: (e) => setAckNote(e.target.value) })),
            React.createElement("button", { type: "button", className: "button secondary", "data-testid": "acknowledge-report", disabled: busy, onClick: () => action('acknowledge', { note: ackNote }, 'Your explicit acknowledgment is recorded. No action completion or impact was inferred.') }, "I have reviewed this report")),
        !!value.acknowledgments.length && React.createElement("details", { className: "report-evidence" },
            React.createElement("summary", null,
                "Acknowledgments (",
                value.acknowledgments.length,
                ")"),
            value.acknowledgments.map((ack, index) => React.createElement("div", { className: "report-event", key: ack.id ?? index },
                React.createElement("b", null, ack.name ?? ack.user_name ?? value.recipients.find(p => p.id === (ack.user_id ?? ack.recipient_id))?.name ?? 'Authorized recipient'),
                React.createElement("small", null, reportDateTime(ack.acknowledged_at ?? ack.created_at ?? ack.at)),
                ack.note && React.createElement("p", null, ack.note)))),
        r.intervention_id && React.createElement("button", { type: "button", className: "button secondary", onClick: openIntervention }, "Open linked action & execution evidence \u2192"),
        React.createElement("div", { className: "report-delivery-ledger" },
            React.createElement("h4", null, "Delivery evidence"),
            value.deliveries.length ? value.deliveries.map(delivery => React.createElement("article", { key: delivery.id },
                React.createElement("div", null,
                    React.createElement("strong", null, delivery.recipient_name ?? value.recipients.find(p => p.id === delivery.recipient_id)?.name ?? 'Authorized recipient'),
                    React.createElement("small", null, delivery.recipient_email ?? value.recipients.find(p => p.id === delivery.recipient_id)?.email)),
                React.createElement(ReportBadge, { value: delivery.status }),
                React.createElement("p", null,
                    reportHuman(delivery.provider ?? 'Not dispatched'),
                    " \u00B7 ",
                    delivery.attempts ?? 0,
                    " attempt(s)",
                    delivery.next_attempt_at ? ' · Next eligible attempt ' + reportDateTime(delivery.next_attempt_at) : ''),
                delivery.last_error_code && React.createElement("p", { className: "report-error-code" }, reportHuman(delivery.last_error_code)),
                delivery.status === 'unknown' && React.createElement(ReportNotice, null, "Acceptance is uncertain. Reconcile with the provider before retrying to avoid duplicate email."),
                perms.retry && ['failed', 'blocked'].includes(delivery.status) && React.createElement(ReportDeliveryRetry, { delivery: delivery, version: r.version, busy: busy, perform: perform }))) : React.createElement(ReportEmpty, null, "No delivery attempts yet."),
            React.createElement("p", { className: "source-note" }, "\u201CAccepted\u201D means a provider accepted the message. Only a verified delivery event marks it delivered. Opens and clicks do not acknowledge a report or demonstrate impact.")),
        React.createElement("details", { className: "report-evidence" },
            React.createElement("summary", null,
                "Report audit timeline (",
                value.events.length,
                ")"),
            React.createElement("ol", { className: "report-timeline" }, value.events.map((event, index) => React.createElement("li", { key: event.id ?? index },
                React.createElement("b", null, reportHuman(event.type ?? event.event_type ?? 'Event')),
                React.createElement("small", null,
                    reportDateTime(event.at ?? event.created_at),
                    event.actor_id ? ' · ' + reportShortId(event.actor_id) : ''),
                event.note && React.createElement("p", null, event.note))))));
}
function ReportDeliveryRetry({ delivery, version, busy, perform }) {
    const [provider, setProvider] = React.useState(''), [reason, setReason] = React.useState('');
    async function retry() {
        const destination = provider || delivery.provider;
        if (!window.confirm(`Retry this definitively failed delivery using ${reportHuman(destination)}?\n\nRecipient: ${delivery.recipient_email}\n\nEvery scope, configuration, and live-send gate will be checked again. This action does not resend any accepted or uncertain delivery.`))
            return;
        await perform(() => post('/reporting/deliveries/' + delivery.id + '/retry', { expected_version: version, reason, ...(provider ? { provider } : {}) }), 'Retry queued after a fresh safety check. Provider outcome remains visible in the delivery record.');
    }
    return React.createElement("details", { className: "report-retry" },
        React.createElement("summary", null, "Retry or choose an approved alternative"),
        React.createElement("p", null, "Available only because this attempt was definitively unsuccessful or blocked before sending."),
        React.createElement("div", { className: "report-form" },
            React.createElement("label", null,
                "Delivery provider",
                React.createElement("select", { value: provider, onChange: (e) => setProvider(e.target.value) },
                    React.createElement("option", { value: "" },
                        "Keep recorded provider (",
                        reportHuman(delivery.provider),
                        ")"),
                    React.createElement("option", { value: "sendgrid" }, "Twilio SendGrid"),
                    React.createElement("option", { value: "ses" }, "Amazon SES"),
                    React.createElement("option", { value: "smtp" }, "Company SMTP"),
                    React.createElement("option", { value: "console" }, "Local preview only"))),
            React.createElement("label", null,
                "Retry decision note",
                React.createElement("textarea", { rows: 2, maxLength: 1200, minLength: 10, value: reason, onChange: (e) => setReason(e.target.value), placeholder: "Record why this retry or alternative provider is appropriate." })),
            React.createElement("button", { type: "button", className: "button secondary", disabled: busy || reason.trim().length < 10, onClick: retry }, "Queue reviewed retry")));
}
function Schedules({ b, context, recipients, recipientsLoading, items, loading, error, busy, perform, interventions, canWrite }) {
    const [formOpen, setFormOpen] = React.useState(false), [name, setName] = React.useState(''), [kind, setKind] = React.useState('progress'), [cadence, setCadence] = React.useState('weekly'), [trigger, setTrigger] = React.useState('overdue'), [timezone, setTimezone] = React.useState(Intl.DateTimeFormat().resolvedOptions().timeZone || 'America/New_York'), [nextRun, setNextRun] = React.useState(reportNextHour), [chosen, setChosen] = React.useState([]), [interventionId, setInterventionId] = React.useState(''), [periodStrategy, setPeriodStrategy] = React.useState('latest');
    const targetTeams = context.team_ids.length ? context.team_ids : b.teams.filter(t => (!context.department_id || t.department_id === context.department_id) && (!context.unit_id || b.departments.find(d => d.id === t.department_id)?.unit_id === context.unit_id)).map(t => t.id);
    const recipientKey = recipients.map(r => r.id).join('|');
    React.useEffect(() => setChosen(ids => ids.filter(id => recipients.some(r => r.id === id))), [recipientKey]);
    async function save(e) { e.preventDefault(); const due = new Date(nextRun); if (!Number.isFinite(due.getTime())) {
        await perform(() => Promise.reject(new Error('Choose a valid first-run time.')), '');
        return;
    } const result = await perform(() => post('/reporting/schedules', { name, kind, context, recipient_ids: chosen, cadence, timezone, period_strategy: periodStrategy, next_run_at: due.toISOString(), trigger: cadence === 'event' ? trigger : null, intervention_id: interventionId || null }), 'Schedule created. Each run generates a fresh draft for human review.'); if (result) {
        setFormOpen(false);
        setName('');
        setChosen([]);
    } }
    return React.createElement(React.Fragment, null,
        React.createElement(ReportNotice, null,
            React.createElement("strong", null, "Automatic preparation, reviewed delivery."),
            " Schedules and event rules create report drafts. Each new snapshot still needs approval before any email is queued."),
        React.createElement(ReportSection, { title: "Report schedules & event rules", subtitle: "Use a recurring cadence or a recorded business event to prepare the next briefing.", action: canWrite ? React.createElement("button", { type: "button", className: "button secondary", onClick: () => setFormOpen(x => !x) }, formOpen ? 'Close schedule builder' : '+ Add schedule') : undefined },
            formOpen && canWrite && React.createElement("form", { className: "report-form report-schedule-builder", onSubmit: save },
                React.createElement("div", { className: "report-grid-two" },
                    React.createElement("label", null,
                        "Schedule name",
                        React.createElement("input", { required: true, minLength: 3, maxLength: 120, placeholder: "Weekly manager action review", value: name, onChange: (e) => setName(e.target.value) })),
                    React.createElement("label", null,
                        "Report type",
                        React.createElement("select", { value: kind, onChange: (e) => setKind(e.target.value) }, Object.entries(KIND_LABELS).map(([id, label]) => React.createElement("option", { key: id, value: id }, label)))),
                    React.createElement("label", null,
                        "Cadence",
                        React.createElement("select", { value: cadence, onChange: (e) => setCadence(e.target.value) }, [['weekly', 'Weekly'], ['monthly', 'Monthly'], ['quarterly', 'Quarterly'], ['event', 'Business event']].map(([id, label]) => React.createElement("option", { key: id, value: id }, label)))),
                    React.createElement("label", null,
                        "Schedule time zone",
                        React.createElement("input", { required: true, maxLength: 64, value: timezone, onChange: (e) => setTimezone(e.target.value) }),
                        React.createElement("small", null, "IANA zone, for example America/New_York."))),
                cadence === 'event' && React.createElement("label", null,
                    "Trigger",
                    React.createElement("select", { value: trigger, onChange: (e) => setTrigger(e.target.value) },
                        React.createElement("option", { value: "attention" }, "Team attention threshold"),
                        React.createElement("option", { value: "overdue" }, "Overdue action or task"),
                        React.createElement("option", { value: "intervention_approved" }, "Intervention approved"),
                        React.createElement("option", { value: "evaluation_completed" }, "Evaluation completed"))),
                React.createElement("label", null,
                    "Reporting period policy",
                    React.createElement("select", { value: periodStrategy, onChange: (e) => setPeriodStrategy(e.target.value) },
                        React.createElement("option", { value: "latest" }, "Latest published quarter in this authorized scope"),
                        React.createElement("option", { value: "selected" }, "Keep the selected quarter for follow-up reports"))),
                React.createElement("label", null,
                    "First eligible run ",
                    React.createElement("span", { className: "muted" }, "(enter in your browser\u2019s local time)"),
                    React.createElement("input", { type: "datetime-local", required: true, value: nextRun, onChange: (e) => setNextRun(e.target.value) })),
                React.createElement("p", { className: "source-note" },
                    "The schedule retains the current ",
                    targetTeams.length,
                    "-team scope and ",
                    periodStrategy === 'latest' ? 'selects the newest published data quarter at each run' : 'uses the selected quarter ' + context.period,
                    ". It does not assume the calendar quarter has published data. Recipient access is checked again at every run."),
                React.createElement("label", null,
                    "Linked intervention ",
                    React.createElement("span", { className: "muted" }, "(optional)"),
                    React.createElement("select", { value: interventionId, onChange: (e) => setInterventionId(e.target.value) },
                        React.createElement("option", { value: "" }, "All eligible actions in the selected scope"),
                        interventions.filter(iv => targetTeams.includes(iv.team_id)).map(iv => React.createElement("option", { key: iv.id, value: iv.id }, iv.title)))),
                React.createElement(ReportRecipients, { items: recipients, value: chosen, onChange: setChosen, loading: recipientsLoading }),
                React.createElement("button", { className: "button", type: "submit", disabled: busy || !chosen.length || chosen.length > 20 || recipientsLoading }, "Create draft schedule")),
            loading && !items.length ? React.createElement(ReportBusy, null) : error ? React.createElement(ReportErrorState, { error: error }) : items.length ? React.createElement("div", { className: "report-schedule-list" }, items.map(item => React.createElement("article", { key: item.id },
                React.createElement("div", null,
                    React.createElement("h3", null, item.name),
                    React.createElement("p", null,
                        KIND_LABELS[item.kind] ?? reportHuman(item.kind),
                        " \u00B7 ",
                        reportHuman(item.cadence),
                        item.trigger ? ' / ' + reportHuman(item.trigger) : ''),
                    React.createElement("small", null,
                        "Next eligible run ",
                        reportDateTime(item.next_run_at),
                        " \u00B7 ",
                        item.timezone,
                        " \u00B7 v",
                        item.version),
                    item.last_error_code && React.createElement("p", { className: "report-error-code" }, reportHuman(item.last_error_code))),
                React.createElement("div", { className: "report-schedule-actions" },
                    React.createElement(ReportBadge, { value: item.active ? 'active' : 'paused' }),
                    canWrite && React.createElement("button", { type: "button", className: "button secondary", disabled: busy, onClick: () => perform(() => api('/reporting/schedules/' + item.id, { method: 'PATCH', body: JSON.stringify({ active: !item.active, expected_version: item.version }) }), item.active ? 'Schedule paused.' : 'Schedule resumed. All future drafts still require review.') }, item.active ? 'Pause' : 'Resume'))))) : React.createElement(ReportEmpty, null, "No schedules configured. Add a draft preparation rule when regular management follow-up is useful.")));
}
function EmailConfiguration({ value, loading, error, isAdmin, onRefresh }) {
    return React.createElement(ReportSection, { title: "Email delivery configuration", subtitle: "Provider configuration is stored separately on the server. No passwords or API keys are exposed to the browser.", action: React.createElement("button", { type: "button", className: "button secondary", onClick: onRefresh }, "Refresh readiness") }, loading && !value ? React.createElement(ReportBusy, null) : error ? React.createElement(ReportErrorState, { error: error, reload: onRefresh }) : value && React.createElement(React.Fragment, null,
        value.error && React.createElement(ReportNotice, { error: true }, value.error),
        React.createElement("div", { className: "report-provider-grid" }, [['sendgrid', 'Twilio SendGrid', 'Transactional email through the SendGrid API.'], ['ses', 'Amazon SES', 'AWS SES API with server-side AWS credentials.'], ['smtp', 'Company SMTP', 'Your approved corporate mail relay over TLS.']].map(([provider, title, description]) => React.createElement("article", { key: provider, className: value.provider === provider ? 'selected' : '' },
            React.createElement("h3", null, title),
            React.createElement("p", null, description),
            React.createElement(ReportBadge, { value: value.provider === provider ? 'selected' : 'available' })))),
        React.createElement("div", { className: "report-settings-grid" },
            React.createElement("div", null,
                React.createElement("span", null, "Current provider"),
                React.createElement("b", null, reportHuman(value.provider ?? 'Not configured'))),
            React.createElement("div", null,
                React.createElement("span", null, "Live delivery"),
                React.createElement("b", null, value.live_enabled ? 'Enabled by operator' : 'Disabled')),
            React.createElement("div", null,
                React.createElement("span", null, "Configuration ready"),
                React.createElement("b", null, value.configured ? 'Yes' : 'No')),
            React.createElement("div", null,
                React.createElement("span", null, "Queue readiness"),
                React.createElement("b", null, value.send_ready ? 'Ready' : 'Needs configuration')),
            React.createElement("div", null,
                React.createElement("span", null, "Sender"),
                React.createElement("b", null, value.from_email || 'Not configured')),
            React.createElement("div", null,
                React.createElement("span", null, "Reply-to"),
                React.createElement("b", null, value.reply_to || 'Not configured'))),
        React.createElement(ReportNotice, null, value.provider === 'console' ? 'Preview mode renders messages locally without contacting an email provider. Simulated delivery is labeled separately.' : value.provider === 'disabled' ? 'Delivery is disabled. You can still prepare and review reports.' : 'Only an approved report can be queued. Recipient scope is checked again immediately before dispatch.'),
        isAdmin && React.createElement("div", { className: "report-configuration-guide" },
            React.createElement("h3", null, "Configure the provider on the server"),
            React.createElement("p", null,
                "Use ",
                React.createElement("code", null, value.config_file || 'config/email.env'),
                " and the documented template. Store API keys, SMTP credentials and AWS secrets in environment variables or secret files; never paste them into a report."),
            React.createElement("p", null,
                "Allowed recipient domains: ",
                React.createElement("b", null, value.allowed_recipient_domains?.length ? value.allowed_recipient_domains.join(', ') : 'Not configured for live delivery')),
            React.createElement("p", null,
                "Authenticated application links: ",
                React.createElement("code", null, value.app_base_url || 'Not configured')),
            React.createElement("p", null,
                "Setup instructions: ",
                React.createElement("code", null, "docs/EMAIL_CONFIGURATION.md"),
                ". Provider changes affect future deliveries; an uncertain send must be reconciled before any retry or manual fallback.")),
        React.createElement("div", { className: "report-evidence" },
            React.createElement("h3", null, "Delivery interpretation"),
            React.createElement("ul", null,
                React.createElement("li", null, "Provider acceptance is distinct from verified delivery."),
                React.createElement("li", null, "Opening an email or clicking a link is not manager acknowledgment."),
                React.createElement("li", null, "Manager acknowledgment does not verify action completion or business impact."),
                React.createElement("li", null, "Changing provider does not automatically resend an uncertain message."),
                (value.limitations ?? []).map((text, i) => React.createElement("li", { key: i }, text))))));
}
//# sourceMappingURL=reporting.js.map