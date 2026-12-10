import { api, post, useQuery } from './api.js';
import { useStore, refresh, setState, askGrowth } from './store.js';
import { DataTable, LineChart, ReadableValue, fmt, palette } from './charts.js';
const growthBase = '/growth';
const growthEditors = ['org_admin', 'platform_admin', 'people_analyst', 'hr_partner'];
const growthProtocolEditors = [...growthEditors, 'team_manager'];
const growthReviewers = ['org_admin', 'platform_admin', 'approver', 'hr_partner'];
const growthHuman = (text) => typeof text === 'string' ? text.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase()) : 'Unavailable';
const growthIsNumber = (value) => typeof value === 'number' && Number.isFinite(value);
const growthSelectedValues = (event) => Array.from(event.currentTarget.selectedOptions, (option) => option.value);
const growthShortDate = (value) => value ? new Date(value + 'T00:00:00Z').toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }) : 'Not recorded';
const growthFamilyLabel = (family) => family === 'authorized_external' ? 'Authorized external instrument' : family === 'custom' ? 'Custom instrument' : growthHuman(family);
const growthMeasureKey = (plan) => plan.measure_reference?.measure_id ?? plan.outcome;
const growthMetricValue = (value, unit = 'points') => growthIsNumber(value) ? `${fmt(value, 2)} ${unit}` : 'Withheld or unavailable';
const growthTeamName = (b, id) => b.teams.find(team => team.id === id)?.name ?? 'Authorized team';
function growthScopedTeams(b, context) {
    return b.teams.filter(team => {
        const department = b.departments.find(item => item.id === team.department_id);
        return (!context.team_ids.length || context.team_ids.includes(team.id)) && (!context.department_id || team.department_id === context.department_id) && (!context.unit_id || department?.unit_id === context.unit_id);
    });
}
function GrowthBadge({ status, children }) { return React.createElement("span", { className: 'badge ' + (['approved', 'published', 'released', 'calculated'].includes(status ?? '') ? 'teal' : ['rejected', 'failed'].includes(status ?? '') ? 'red' : ['draft', 'validated', 'staged', 'inconclusive', 'protected', 'missing'].includes(status ?? '') ? 'amber' : 'neutral') }, children ?? growthHuman(status)); }
function GrowthPanel({ title, eyebrow, children, action, className = '' }) { return React.createElement("section", { className: 'panel growth-panel ' + className },
    React.createElement("div", { className: "panel-heading" },
        React.createElement("div", null,
            eyebrow && React.createElement("span", { className: "eyebrow" }, eyebrow),
            React.createElement("h2", null, title)),
        action),
    children); }
function GrowthEmpty({ title, children }) { return React.createElement("div", { className: "growth-empty" },
    React.createElement("span", { className: "growth-empty-icon", "aria-hidden": "true" }, "\u2197"),
    React.createElement("h3", null, title),
    React.createElement("p", null, children)); }
function GrowthError({ message, retry }) { return message ? React.createElement("div", { className: "error-box", role: "alert" },
    React.createElement("p", null, message),
    retry && React.createElement("button", { className: "button secondary", onClick: retry }, "Try again")) : null; }
function useGrowthAction() {
    const [busy, setBusy] = React.useState(false), [error, setError] = React.useState(''), [message, setMessage] = React.useState('');
    const mounted = React.useRef(true);
    React.useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
    return { busy, error, message, run: async (work, success = 'Saved.') => {
            if (busy)
                return;
            setBusy(true);
            setError('');
            setMessage('');
            try {
                await work();
                refresh();
                if (mounted.current)
                    setMessage(success);
            }
            catch (error) {
                if (mounted.current)
                    setError(error instanceof Error ? error.message : 'Unable to complete this step.');
            }
            finally {
                if (mounted.current)
                    setBusy(false);
            }
        } };
}
function GrowthActionStatus({ action }) { return React.createElement(React.Fragment, null,
    action.busy && React.createElement("p", { className: "growth-status", role: "status" },
        React.createElement("span", { className: "spinner" }),
        "Saving and validating\u2026"),
    React.createElement(GrowthError, { message: action.error }),
    action.message && React.createElement("p", { className: "inline-note", role: "status" }, action.message)); }
function GrowthReviewForm({ b, record, path, label = 'Independent review', onReviewed, reviewBody = {} }) {
    const action = useGrowthAction(), [note, setNote] = React.useState('');
    const author = record.author_id ?? record.creator_id ?? record.actor_id;
    const minimum = reviewBody.version ? 20 : 12;
    if (author === b.user.id)
        return React.createElement("p", { className: "inline-note growth-review-note" }, "This is your record. A different authorized reviewer must inspect it and record a decision.");
    if (!growthReviewers.includes(b.user.role))
        return React.createElement("p", { className: "source-note" }, "An authorized reviewer can record the publication decision.");
    return React.createElement("form", { className: "growth-review form-stack", onSubmit: (event) => { event.preventDefault(); void action.run(async () => { await post(path, { ...reviewBody, approve: true, note }); onReviewed?.(); }, 'Review recorded.'); } },
        React.createElement("h3", null, label),
        React.createElement("label", null,
            "Review rationale",
            React.createElement("textarea", { required: true, minLength: minimum, maxLength: 3000, value: note, onChange: (event) => setNote(event.currentTarget.value), placeholder: "Record the source, scoring, privacy and coverage checks supporting your decision." })),
        React.createElement("div", { className: "button-row" },
            React.createElement("button", { className: "button", disabled: action.busy || note.trim().length < minimum }, "Approve record"),
            React.createElement("button", { type: "button", className: "button secondary", disabled: action.busy || note.trim().length < minimum, onClick: () => void action.run(async () => { await post(path, { ...reviewBody, approve: false, note }); onReviewed?.(); }, 'Record rejected with your rationale.') }, "Reject record")),
        React.createElement(GrowthActionStatus, { action: action }));
}
function DefinitionFacts({ definition }) { return React.createElement("dl", { className: "growth-facts" },
    React.createElement("div", null,
        React.createElement("dt", null, "Instrument family"),
        React.createElement("dd", null, growthFamilyLabel(definition.family))),
    React.createElement("div", null,
        React.createElement("dt", null, "Definition version"),
        React.createElement("dd", null, definition.version)),
    React.createElement("div", null,
        React.createElement("dt", null, "Classification"),
        React.createElement("dd", null, definition.synthetic ? 'Fictional demonstration' : 'Organizational data')),
    React.createElement("div", null,
        React.createElement("dt", null, "Source reference"),
        React.createElement("dd", null, definition.source_reference))); }
function MeasureIdentity({ measure }) { return React.createElement("div", { className: "growth-measure-identity" },
    React.createElement("div", null,
        React.createElement("strong", null, measure.label),
        React.createElement("span", null,
            growthFamilyLabel(measure.family),
            " \u00B7 ",
            measure.definition_id ? `Definition ${measure.definition_version}` : 'Established custom dimension',
            " \u00B7 ",
            measure.scoring_version ?? 'Source scoring')),
    React.createElement(GrowthBadge, null, growthIsNumber(measure.minimum) && growthIsNumber(measure.maximum) ? `${measure.minimum}–${measure.maximum} ${measure.unit}` : measure.unit)); }
export function GrowthWorkspace({ b }) {
    const s = useStore(), [tab, setTab] = React.useState('results');
    const definitions = useQuery(growthBase + '/definitions', s.refreshTick), waves = useQuery(growthBase + '/waves', s.refreshTick), catalog = useQuery(growthBase + '/catalog', s.refreshTick);
    const [selectedMeasure, setSelectedMeasure] = React.useState('custom_growth_development');
    React.useEffect(() => { const measure = s.result?.data?.growth?.measure; if (s.result?.intent === 'growth' && measure?.id)
        setSelectedMeasure(measure.id); }, [s.result?.turn_id]);
    const approved = (definitions.data ?? []).filter(item => item.state === 'approved');
    return React.createElement("div", { className: "growth-workspace" },
        React.createElement("section", { className: "growth-hero" },
            React.createElement("div", null,
                React.createElement("span", { className: "eyebrow" }, "GROWTH & DEVELOPMENT"),
                React.createElement("h2", null, "Make development measurable."),
                React.createElement("p", null, "Connect opportunities to learn, the support people receive and the skills they apply. Compare released measures in their original units, with the evidence behind every result.")),
            React.createElement("div", { className: "growth-loop", "aria-label": "Measurement workflow" },
                React.createElement("span", null,
                    React.createElement("b", null, "01"),
                    " Define"),
                React.createElement("span", null,
                    React.createElement("b", null, "02"),
                    " Measure"),
                React.createElement("span", null,
                    React.createElement("b", null, "03"),
                    " Apply"),
                React.createElement("span", null,
                    React.createElement("b", null, "04"),
                    " Learn"))),
        React.createElement("div", { className: "growth-summary-strip" },
            React.createElement("div", null,
                React.createElement("strong", null, approved.length),
                React.createElement("span", null,
                    "approved instrument ",
                    approved.length === 1 ? 'version' : 'versions')),
            React.createElement("div", null,
                React.createElement("strong", null, waves.data?.length ?? 0),
                React.createElement("span", null, "measurement waves")),
            React.createElement("div", null,
                React.createElement("strong", null, catalog.data?.length ?? 0),
                React.createElement("span", null, "registered measures")),
            React.createElement("div", null,
                React.createElement(GrowthBadge, null, b.organization.synthetic ? 'Fictional data' : 'Organizational data'),
                React.createElement("span", null, "Independent review before publication"))),
        React.createElement("nav", { className: "growth-tabs", "aria-label": "Growth workspace" }, [['results', 'Results & coverage'], ['definitions', 'Measure definitions'], ['data', 'Waves & imports'], ['delivery', 'Delivery evidence'], ['pilots', 'Pilot protocols']].map(([key, label]) => React.createElement("button", { key: key, type: "button", "aria-current": tab === key ? 'page' : undefined, onClick: () => setTab(key) }, label))),
        React.createElement(GrowthError, { message: catalog.error ?? definitions.error ?? waves.error, retry: () => { catalog.reload(); definitions.reload(); waves.reload(); } }),
        tab === 'results' && React.createElement(GrowthResults, { b: b, measures: catalog.data ?? [], waves: waves.data ?? [], selected: selectedMeasure, onSelect: setSelectedMeasure, onImport: () => setTab('data') }),
        tab === 'definitions' && React.createElement(DefinitionWorkspace, { b: b, definitions: definitions.data ?? [], onOpenMeasure: id => { setSelectedMeasure(id); setTab('results'); } }),
        tab === 'data' && React.createElement(GrowthDataWorkspace, { b: b, definitions: definitions.data ?? [], waves: waves.data ?? [], onResults: id => { setSelectedMeasure(id); setTab('results'); } }),
        tab === 'delivery' && React.createElement(GrowthDeliveryWorkspace, { b: b, measures: catalog.data ?? [], waves: waves.data ?? [] }),
        tab === 'pilots' && React.createElement(GrowthPilotWorkspace, { b: b, measures: catalog.data ?? [], waves: waves.data ?? [] }));
}
function NativeTrend({ rows, measure, waves, title }) {
    const caption = React.useId(), width = 660, height = 255, left = 48, right = 30, top = 25, bottom = 56;
    const values = rows.flatMap(row => growthIsNumber(row.value) ? [row.value] : []);
    if (!values.length)
        return React.createElement(GrowthEmpty, { title: "No released values to plot" }, "Missing and protected cells remain gaps. Publish eligible measurements or adjust the selected waves.");
    const minimum = growthIsNumber(measure.minimum) ? measure.minimum : Math.min(0, ...values), maximum = growthIsNumber(measure.maximum) ? measure.maximum : Math.max(1, ...values), span = maximum - minimum || 1;
    const x = (index) => left + index * (width - left - right) / Math.max(1, rows.length - 1), y = (value) => top + (maximum - value) / span * (height - top - bottom);
    let path = '', open = false;
    rows.forEach((row, index) => { if (!growthIsNumber(row.value)) {
        open = false;
        return;
    } path += `${open ? 'L' : 'M'}${x(index)},${y(row.value)} `; open = true; });
    const label = (row) => waves.find(wave => wave.id === (row.wave_id ?? row.period))?.label ?? row.period;
    return React.createElement("figure", { className: "growth-native-chart" },
        React.createElement("figcaption", { id: caption },
            React.createElement("strong", null, title),
            React.createElement("span", null,
                measure.unit,
                " \u00B7 Native scale ",
                minimum,
                "\u2013",
                maximum,
                " \u00B7 ",
                measure.direction === 'lower' ? 'Lower' : 'Higher',
                " is the planned favorable direction")),
        React.createElement("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-labelledby": caption },
            [0, .25, .5, .75, 1].map((fraction, index) => React.createElement("g", { key: index },
                React.createElement("line", { x1: left, x2: width - right, y1: top + fraction * (height - top - bottom), y2: top + fraction * (height - top - bottom), className: "grid-line" }),
                React.createElement("text", { x: left - 10, y: top + fraction * (height - top - bottom) + 4, textAnchor: "end" }, fmt(maximum - fraction * span, span <= 5 ? 1 : 0)))),
            React.createElement("path", { d: path, stroke: palette[0], strokeWidth: "3", fill: "none" }),
            rows.map((row, index) => React.createElement("g", { key: row.wave_id ?? row.period ?? index },
                growthIsNumber(row.value) ? React.createElement("circle", { cx: x(index), cy: y(row.value), r: "5", fill: palette[0] },
                    React.createElement("title", null, `${label(row)}: ${fmt(row.value, 2)} ${measure.unit}; valid responses: ${row.valid_n ?? 'not available'}`)) : React.createElement("g", null,
                    React.createElement("line", { x1: x(index) - 4, x2: x(index) + 4, y1: height - bottom - 4, y2: height - bottom + 4, stroke: "#9aaab6" }),
                    React.createElement("line", { x1: x(index) - 4, x2: x(index) + 4, y1: height - bottom + 4, y2: height - bottom - 4, stroke: "#9aaab6" }),
                    React.createElement("title", null, `${label(row)}: ${growthHuman(row.status ?? 'missing')}`)),
                (rows.length <= 6 || index === 0 || index === rows.length - 1 || index % Math.ceil(rows.length / 5) === 0) && React.createElement("text", { x: x(index), y: height - bottom + 24, textAnchor: "middle" }, String(label(row)).length > 18 ? String(label(row)).slice(0, 17) + '…' : label(row))))),
        React.createElement("p", { className: "source-note" }, "Lines connect available values within one definition and scoring version. A change over time is an observation; it does not establish what caused it."));
}
function GrowthResults({ b, measures, waves, selected, onSelect, onImport }) {
    const s = useStore(), action = useGrowthAction(), [waveIds, setWaveIds] = React.useState([]), [team, setTeam] = React.useState(''), [evidence, setEvidence] = React.useState(null);
    const measure = measures.find(item => item.id === selected) ?? measures[0];
    const measureWaves = waves.filter(wave => wave.definition_id === measure?.definition_id).sort((a, b) => a.start_date.localeCompare(b.start_date));
    const authorized = growthScopedTeams(b, s.context), activeWaveIds = waveIds.filter(id => measureWaves.some(wave => wave.id === id));
    const periods = b.periods.filter(period => period.id <= s.context.period).map(period => period.id).slice(-8);
    const query = new URLSearchParams({ measure_id: measure?.id ?? selected, team_ids: authorized.map(item => item.id).join(',') });
    if (measure?.definition_id) {
        if (activeWaveIds.length)
            query.set('wave_ids', activeWaveIds.join(','));
        else if (measureWaves.length)
            query.set('wave_ids', measureWaves.map(wave => wave.id).join(','));
    }
    else
        query.set('periods', periods.join(','));
    const data = useQuery(measure && authorized.length && (measure.definition_id ? measureWaves.length : true) ? growthBase + '/measurements?' + query.toString() : null, s.refreshTick);
    const result = data.data, rows = result?.rows ?? [], eligible = rows.filter(row => growthIsNumber(row.value)), withheld = rows.filter(row => !growthIsNumber(row.value));
    const currentTeam = team && authorized.some(item => item.id === team) ? team : '';
    const rollup = result?.weighted_rollup ?? result?.rollup ?? [];
    const plotRows = currentTeam ? rows.filter(row => row.team_id === currentTeam) : rollup;
    const latest = plotRows.filter(row => growthIsNumber(row.value)).at(-1), previous = plotRows.filter(row => growthIsNumber(row.value)).at(-2);
    const detailRows = rows.map(row => ({ team: growthTeamName(b, row.team_id), window: measureWaves.find(wave => wave.id === (row.wave_id ?? row.period))?.label ?? row.period, status: growthHuman(row.status), native_value: growthIsNumber(row.value) ? row.value : null, valid_responses: row.valid_n, eligible: row.eligible_n ?? null, responded: row.responded_n ?? null, missing: row.missing_n ?? null, unscored: row.unscored_n ?? null, source_refs: row.source_refs ?? [] }));
    return React.createElement(React.Fragment, null,
        React.createElement(GrowthPanel, { title: "Growth outcomes", eyebrow: "PUBLISHED MEASURES", action: React.createElement("button", { className: "button secondary", onClick: onImport }, "Import a measurement") },
            React.createElement("div", { className: "form-grid growth-result-controls" },
                React.createElement("label", null,
                    "Growth measure",
                    React.createElement("select", { value: measure?.id ?? selected, onChange: (event) => { onSelect(event.currentTarget.value); setWaveIds([]); setEvidence(null); } }, measures.map(item => React.createElement("option", { key: item.id, value: item.id },
                        item.label,
                        " \u00B7 ",
                        item.definition_id ? `v${item.definition_version}` : 'established custom')))),
                React.createElement("label", null,
                    "Chart scope",
                    React.createElement("select", { value: currentTeam, onChange: (event) => setTeam(event.currentTarget.value) },
                        React.createElement("option", { value: "" }, "Released teams \u00B7 response-weighted"),
                        authorized.map(item => React.createElement("option", { key: item.id, value: item.id }, item.name)))),
                measure?.definition_id && React.createElement("label", { className: "growth-span" },
                    "Measurement waves",
                    React.createElement("select", { multiple: true, value: activeWaveIds, size: Math.min(5, Math.max(2, measureWaves.length)), onChange: (event) => setWaveIds(growthSelectedValues(event)) }, measureWaves.map(wave => React.createElement("option", { key: wave.id, value: wave.id },
                        wave.label,
                        " \u00B7 ",
                        growthShortDate(wave.end_date)))),
                    React.createElement("small", null, "Leave all unselected to include every wave for this definition. Hold Ctrl / Command to select several."))),
            measure && React.createElement(MeasureIdentity, { measure: measure }),
            React.createElement(GrowthError, { message: data.error, retry: data.reload }),
            data.loading && React.createElement("p", { role: "status" }, "Loading released measurements\u2026"),
            measure?.notice && React.createElement("p", { className: "source-note" }, measure.notice),
            measure?.definition_id && !measureWaves.length ? React.createElement(GrowthEmpty, { title: "Create the first measurement wave" }, "Register the collection dates, stage the export and ask a separate reviewer to publish eligible aggregates.") : !authorized.length ? React.createElement(GrowthEmpty, { title: "No teams in this scope" }, "Change the team or department filters to include authorized teams.") : result && React.createElement(React.Fragment, null,
                React.createElement("div", { className: "growth-kpis" },
                    React.createElement("div", null,
                        React.createElement("span", null, "Latest released value"),
                        React.createElement("strong", null, latest ? fmt(latest.value, 2) : 'Unavailable'),
                        React.createElement("small", null,
                            measure?.unit,
                            " \u00B7 ",
                            currentTeam ? growthTeamName(b, currentTeam) : 'Response-weighted released teams')),
                    React.createElement("div", null,
                        React.createElement("span", null, "Observed change"),
                        React.createElement("strong", null, latest && previous ? `${latest.value - previous.value > 0 ? '+' : ''}${fmt(latest.value - previous.value, 2)}` : 'Unavailable'),
                        React.createElement("small", null, latest && previous ? 'From previous released wave or period' : 'Two released observations required')),
                    React.createElement("div", null,
                        React.createElement("span", null, "Released team measurements"),
                        React.createElement("strong", null, eligible.length),
                        React.createElement("small", null,
                            withheld.length,
                            " withheld or unavailable"))),
                !result.compatible ? React.createElement("div", { className: "inline-note amber" },
                    React.createElement("strong", null, "Comparison withheld"),
                    React.createElement("p", null, "The selected observations do not share a compatible instrument and scoring definition. Select compatible measurements before comparing.")) : measure && React.createElement(NativeTrend, { rows: plotRows, measure: result.measure ?? measure, waves: measureWaves, title: currentTeam ? `${growthTeamName(b, currentTeam)} · Growth over time` : 'Growth over time · Released teams' }))),
        React.createElement("div", { className: "growth-two-col" },
            React.createElement(GrowthPanel, { title: "Coverage & privacy", eyebrow: "WHAT SUPPORTS THE RESULT" },
                React.createElement("p", null, "Each released cell must meet the minimum contributor count. Missing responses and \u201Cnot applicable\u201D responses are tracked separately."),
                React.createElement("div", { className: "growth-coverage-key" },
                    React.createElement("span", null,
                        React.createElement("i", { className: "released" }),
                        "Released: ",
                        eligible.length),
                    React.createElement("span", null,
                        React.createElement("i", { className: "withheld" }),
                        "Withheld or missing: ",
                        withheld.length)),
                result?.limitations?.length ? React.createElement("ul", { className: "growth-limitations" }, result.limitations.map((limitation, index) => React.createElement("li", { key: index }, limitation))) : React.createElement("p", { className: "source-note" }, "Coverage and source limitations appear with published data."),
                measure?.recall_period && React.createElement("p", null,
                    React.createElement("strong", null, "Recall period:"),
                    " ",
                    measure.recall_period)),
            React.createElement(GrowthPanel, { title: "Use the evidence", eyebrow: "NEXT DECISION" },
                React.createElement("p", null, "Freeze the selected released measures before linking them to an intervention. Preserve the original metric, source and measurement windows."),
                React.createElement("div", { className: "button-row" },
                    growthEditors.includes(b.user.role) && React.createElement("button", { className: "button", disabled: action.busy || !eligible.some(row => !currentTeam || row.team_id === currentTeam) || result?.compatible === false, onClick: () => void action.run(async () => { const next = await post(growthBase + '/evidence', { measure_id: measure?.id, team_ids: currentTeam ? [currentTeam] : authorized.map(item => item.id), wave_ids: measure?.definition_id ? (activeWaveIds.length ? activeWaveIds : measureWaves.map(wave => wave.id)) : [], periods: measure?.definition_id ? [] : periods }); setEvidence(next); }, 'Released measurement evidence saved.') }, "Save measurement evidence"),
                    React.createElement("button", { className: "button secondary", onClick: () => askGrowth(`What do the released ${measure?.label ?? 'Growth and Development'} measurements show for ${currentTeam ? growthTeamName(b, currentTeam) : 'the selected teams'}? State the metric, units, coverage and limitations.`, { measure_id: measure?.id ?? selected, wave_ids: measure?.definition_id ? (activeWaveIds.length ? activeWaveIds : measureWaves.map(wave => wave.id)) : [], ...(currentTeam ? { team_ids: [currentTeam] } : {}) }) }, "Ask about growth")),
                evidence && React.createElement("div", { className: "inline-note" },
                    React.createElement("strong", null, "Evidence reference"),
                    React.createElement("p", { className: "growth-reference" }, evidence.id ?? evidence.evidence_id),
                    React.createElement("p", null, "Use this reference in the delivery record or intervention proposal.")),
                React.createElement(GrowthActionStatus, { action: action }))),
        React.createElement(GrowthPanel, { title: "Released measurements & source lineage" },
            React.createElement(DataTable, { rows: detailRows, expanded: true, summary: "Native values, valid counts and source references", columns: [{ key: 'team', label: 'Team' }, { key: 'window', label: 'Wave / period' }, { key: 'status', label: 'Status' }, { key: 'native_value', label: `Native value (${measure?.unit ?? 'points'})` }, { key: 'valid_responses', label: 'Valid n' }, { key: 'eligible', label: 'Eligible n' }, { key: 'responded', label: 'Responded n' }, { key: 'missing', label: 'Missing n' }, { key: 'unscored', label: 'Unscored n' }, { key: 'source_refs', label: 'Source lineage' }] }),
            !detailRows.length && !data.loading && React.createElement("p", { className: "muted" }, "No published cells match this measure and scope.")));
}
const newItem = () => ({ key: 'development_opportunities', label: 'Development opportunities', unit: 'points', minimum: 1, maximum: 5, direction: 'higher', recall_period: 'Past 3 months', na_values: ['N/A', 'NA'], reverse_scored: false });
function DefinitionWorkspace({ b, definitions, onOpenMeasure }) {
    const [creating, setCreating] = React.useState(false), [selected, setSelected] = React.useState(''), [source, setSource] = React.useState(null);
    const chosen = definitions.find(item => item.id === selected) ?? definitions[0];
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "A clear definition comes first."),
                React.createElement("p", null, "Keep custom development measures distinct from authorized external instruments. Version the scale, scoring and missing-response rules before collecting data.")),
            growthEditors.includes(b.user.role) && React.createElement("button", { className: "button", onClick: () => { setSource(null); setCreating(!creating); } }, creating ? 'Close definition form' : 'New measure definition')),
        creating && React.createElement(DefinitionForm, { b: b, source: source, onSaved: definition => { setSelected(definition.id); setCreating(false); } }),
        React.createElement("div", { className: "growth-record-layout" },
            React.createElement(GrowthPanel, { title: "Instrument versions", action: React.createElement(GrowthBadge, null,
                    definitions.length,
                    " records") }, definitions.length ? React.createElement("div", { className: "growth-record-list" }, definitions.map(item => React.createElement("button", { type: "button", key: item.id, "aria-pressed": chosen?.id === item.id, onClick: () => setSelected(item.id) },
                React.createElement("span", null,
                    React.createElement("strong", null, item.label),
                    React.createElement("small", null,
                        growthFamilyLabel(item.family),
                        " \u00B7 Version ",
                        item.version)),
                React.createElement(GrowthBadge, { status: item.state })))) : React.createElement(GrowthEmpty, { title: "No new definitions yet" }, "The established custom Growth and Development measure remains available. Create a versioned definition to add native survey items or composites.")),
            chosen && React.createElement(GrowthPanel, { title: chosen.label, action: React.createElement(GrowthBadge, { status: chosen.state }) },
                React.createElement(DefinitionFacts, { definition: chosen }),
                React.createElement("p", null, chosen.description),
                chosen.family === 'authorized_external' && React.createElement("div", { className: "inline-note" },
                    React.createElement("strong", null, "Authorization and scoring basis"),
                    React.createElement("p", null, chosen.authorization_note ?? 'No authorization note recorded.'),
                    React.createElement("p", null, "Internal approval records permission and scoring checks. It does not confer vendor certification.")),
                React.createElement(DataTable, { rows: chosen.items.map(item => ({ ...item, scale: `${item.minimum}–${item.maximum}`, direction: growthHuman(item.direction), na_values: item.na_values.join(', ') })), expanded: true, summary: "Item scoring definitions", columns: [{ key: 'key', label: 'Item key' }, { key: 'label', label: 'Label' }, { key: 'scale', label: 'Native scale' }, { key: 'unit', label: 'Unit' }, { key: 'direction', label: 'Favorable direction' }, { key: 'recall_period', label: 'Recall period' }, { key: 'reverse_scored', label: 'Reverse scored' }, { key: 'na_values', label: 'Unscored values' }] }),
                chosen.composites.length > 0 && React.createElement(DataTable, { rows: chosen.composites, summary: "Composite scoring rules", columns: [{ key: 'label', label: 'Composite' }, { key: 'item_keys', label: 'Included items' }, { key: 'weights', label: 'Weights' }, { key: 'missing_policy', label: 'Missing policy' }, { key: 'minimum_answered', label: 'Minimum answered' }, { key: 'scale', label: 'Scale' }, { key: 'direction', label: 'Direction' }] }),
                React.createElement("details", { className: "growth-lineage" },
                    React.createElement("summary", null, "Definition identity and lineage"),
                    React.createElement("dl", { className: "plain-details" },
                        React.createElement("dt", null, "Instrument key"),
                        React.createElement("dd", null, chosen.instrument_key),
                        React.createElement("dt", null, "Definition identifier"),
                        React.createElement("dd", { className: "growth-reference" }, chosen.id),
                        React.createElement("dt", null, "Definition hash"),
                        React.createElement("dd", { className: "growth-reference" }, chosen.definition_hash),
                        chosen.supersedes_id && React.createElement(React.Fragment, null,
                            React.createElement("dt", null, "Previous version"),
                            React.createElement("dd", { className: "growth-reference" }, chosen.supersedes_id)))),
                chosen.review_note && React.createElement("p", { className: "source-note" },
                    "Review rationale: ",
                    chosen.review_note),
                ['draft', 'pending', 'submitted'].includes(chosen.state) && React.createElement(GrowthReviewForm, { key: chosen.id, b: b, record: chosen, path: `${growthBase}/definitions/${chosen.id}/review`, label: "Review the measurement contract" }),
                React.createElement("div", { className: "button-row" },
                    chosen.state === 'approved' && chosen.items.map(item => React.createElement("button", { key: item.key, className: "button secondary", onClick: () => onOpenMeasure(`${chosen.id}::${item.key}`) },
                        "View ",
                        item.label)),
                    growthEditors.includes(b.user.role) && React.createElement("button", { className: "button secondary", onClick: () => { setSource(chosen); setCreating(true); } }, "Create a new version")))));
}
function DefinitionForm({ b, source, onSaved }) {
    const action = useGrowthAction(), [form, setForm] = React.useState({ instrument_key: source?.instrument_key ?? '', label: source?.label ?? '', version: source ? (/^[0-9]+$/.test(source.version) ? String(Number(source.version) + 1) : source.version + '.next') : '1', family: source?.family ?? 'custom', description: source?.description ?? '', source_reference: source?.source_reference ?? '', authorization_note: source?.authorization_note ?? '' });
    const [items, setItems] = React.useState(source ? structuredClone(source.items) : [newItem()]), [composites, setComposites] = React.useState(source ? structuredClone(source.composites) : []);
    React.useEffect(() => { setForm({ instrument_key: source?.instrument_key ?? '', label: source?.label ?? '', version: source ? (/^[0-9]+$/.test(source.version) ? String(Number(source.version) + 1) : source.version + '.next') : '1', family: source?.family ?? 'custom', description: source?.description ?? '', source_reference: source?.source_reference ?? '', authorization_note: source?.authorization_note ?? '' }); setItems(source ? structuredClone(source.items) : [newItem()]); setComposites(source ? structuredClone(source.composites) : []); }, [source?.id]);
    const change = (patch) => setForm(previous => ({ ...previous, ...patch }));
    const itemChange = (index, patch) => setItems(previous => previous.map((item, i) => i === index ? { ...item, ...patch } : item));
    const compositeChange = (index, patch) => setComposites(previous => previous.map((item, i) => i === index ? { ...item, ...patch } : item));
    return React.createElement(GrowthPanel, { title: source ? 'New version of ' + source.label : 'Define a growth instrument', eyebrow: "REVIEW BEFORE USE" },
        React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); void action.run(async () => { const definition = await post(growthBase + '/definitions', { ...form, authorization_note: form.authorization_note || '', items, composites, ...(source ? { supersedes_id: source.id } : {}) }); onSaved(definition); }, 'Definition saved for independent review.'); } },
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Instrument name",
                    React.createElement("input", { required: true, minLength: 4, maxLength: 160, value: form.label, onChange: (event) => change({ label: event.currentTarget.value }) })),
                React.createElement("label", null,
                    "Instrument key",
                    React.createElement("input", { required: true, pattern: "[a-z][a-z0-9_]{1,79}", maxLength: 80, value: form.instrument_key, readOnly: !!source, onChange: (event) => change({ instrument_key: event.currentTarget.value }), placeholder: "development_pulse" }),
                    React.createElement("small", null, "A stable lowercase key; use underscores between words.")),
                React.createElement("label", null,
                    "Version",
                    React.createElement("input", { required: true, maxLength: 40, value: form.version, onChange: (event) => change({ version: event.currentTarget.value }), placeholder: "1 or 2026.1" })),
                React.createElement("label", null,
                    "Instrument family",
                    React.createElement("select", { value: form.family, onChange: (event) => change({ family: event.currentTarget.value }) },
                        React.createElement("option", { value: "custom" }, "Custom organizational measure"),
                        React.createElement("option", { value: "authorized_external" }, "Authorized external instrument")))),
            React.createElement("label", null,
                "Purpose and interpretation",
                React.createElement("textarea", { required: true, minLength: 12, value: form.description, onChange: (event) => change({ description: event.currentTarget.value }), placeholder: "What this measure means and which decisions it can support." })),
            React.createElement("label", null,
                "Source or scoring reference",
                React.createElement("input", { required: true, minLength: 5, value: form.source_reference, onChange: (event) => change({ source_reference: event.currentTarget.value }), placeholder: "Approved survey specification, document or export reference" })),
            form.family === 'authorized_external' && React.createElement("label", null,
                "Authorization and approved scoring basis",
                React.createElement("textarea", { required: true, minLength: 20, value: form.authorization_note, onChange: (event) => change({ authorization_note: event.currentTarget.value }), placeholder: "Record permission to use the instrument, its authorized source and the scoring version that was checked." }),
                React.createElement("small", null, "Enter only content your organization is authorized to use. A custom item is not an official Q12 item.")),
            React.createElement("fieldset", { className: "growth-item-set" },
                React.createElement("legend", null, "Survey items and native scales"),
                items.map((item, index) => React.createElement("section", { className: "growth-item-editor", key: index },
                    React.createElement("div", { className: "growth-item-heading" },
                        React.createElement("h3", null,
                            "Item ",
                            index + 1),
                        items.length > 1 && React.createElement("button", { className: "link", type: "button", onClick: () => { setItems(items.filter((_, i) => i !== index)); setComposites(composites.filter(composite => !composite.item_keys.includes(item.key))); } }, "Remove item")),
                    React.createElement("div", { className: "form-grid" },
                        React.createElement("label", null,
                            "Item label",
                            React.createElement("input", { required: true, minLength: 3, value: item.label, onChange: (event) => itemChange(index, { label: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Item key",
                            React.createElement("input", { required: true, pattern: "[a-z][a-z0-9_]{1,79}", value: item.key, onChange: (event) => itemChange(index, { key: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Scale minimum",
                            React.createElement("input", { required: true, type: "number", step: "any", value: item.minimum, onChange: (event) => itemChange(index, { minimum: Number(event.currentTarget.value) }) })),
                        React.createElement("label", null,
                            "Scale maximum",
                            React.createElement("input", { required: true, type: "number", step: "any", min: item.minimum, value: item.maximum, onChange: (event) => itemChange(index, { maximum: Number(event.currentTarget.value) }) })),
                        React.createElement("label", null,
                            "Native unit",
                            React.createElement("input", { required: true, value: item.unit, onChange: (event) => itemChange(index, { unit: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Favorable direction",
                            React.createElement("select", { value: item.direction, onChange: (event) => itemChange(index, { direction: event.currentTarget.value }) },
                                React.createElement("option", { value: "higher" }, "Higher values"),
                                React.createElement("option", { value: "lower" }, "Lower values"))),
                        React.createElement("label", null,
                            "Recall period",
                            React.createElement("input", { required: true, minLength: 3, value: item.recall_period, onChange: (event) => itemChange(index, { recall_period: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Not-applicable values",
                            React.createElement("input", { value: item.na_values.join(', '), onChange: (event) => itemChange(index, { na_values: event.currentTarget.value.split(',').map((value) => value.trim()).filter(Boolean) }) }))),
                    React.createElement("label", { className: "growth-check" },
                        React.createElement("input", { type: "checkbox", checked: item.reverse_scored, onChange: (event) => itemChange(index, { reverse_scored: event.currentTarget.checked }) }),
                        " Reverse-score this item using its native minimum and maximum"))),
                React.createElement("button", { className: "button secondary", type: "button", onClick: () => setItems([...items, { ...newItem(), key: `item_${items.length + 1}`, label: '' }]) }, "Add another item")),
            React.createElement("fieldset", { className: "growth-item-set" },
                React.createElement("legend", null,
                    "Composite measures ",
                    React.createElement("span", { className: "muted" }, "(optional)")),
                React.createElement("p", null, "Specify exactly which items contribute, their weights and the minimum number answered. A native composite requires compatible item scales."),
                composites.map((composite, index) => React.createElement("section", { key: index, className: "growth-item-editor" },
                    React.createElement("div", { className: "growth-item-heading" },
                        React.createElement("h3", null,
                            "Composite ",
                            index + 1),
                        React.createElement("button", { className: "link", type: "button", onClick: () => setComposites(composites.filter((_, i) => i !== index)) }, "Remove composite")),
                    React.createElement("div", { className: "form-grid" },
                        React.createElement("label", null,
                            "Composite label",
                            React.createElement("input", { required: true, value: composite.label, onChange: (event) => compositeChange(index, { label: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Composite key",
                            React.createElement("input", { required: true, pattern: "[a-z][a-z0-9_]{1,79}", value: composite.key, onChange: (event) => compositeChange(index, { key: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Included items",
                            React.createElement("select", { multiple: true, required: true, value: composite.item_keys, onChange: (event) => { const keys = growthSelectedValues(event); compositeChange(index, { item_keys: keys, weights: Object.fromEntries(keys.map(key => [key, composite.weights[key] ?? 1])), minimum_answered: composite.missing_policy === 'complete' ? keys.length : Math.min(composite.minimum_answered, keys.length) }); } }, items.filter(item => item.key).map(item => React.createElement("option", { key: item.key, value: item.key }, item.label || item.key)))),
                        React.createElement("label", null,
                            "Missing-answer policy",
                            React.createElement("select", { value: composite.missing_policy, onChange: (event) => compositeChange(index, { missing_policy: event.currentTarget.value, ...(event.currentTarget.value === 'complete' ? { minimum_answered: composite.item_keys.length } : {}) }) },
                                React.createElement("option", { value: "complete" }, "Require every included item"),
                                React.createElement("option", { value: "available" }, "Use available items above minimum"))),
                        React.createElement("label", null,
                            "Minimum items answered",
                            React.createElement("input", { required: true, type: "number", min: "1", max: Math.max(1, composite.item_keys.length), readOnly: composite.missing_policy === 'complete', value: composite.minimum_answered, onChange: (event) => compositeChange(index, { minimum_answered: Number(event.currentTarget.value) }) })),
                        React.createElement("label", null,
                            "Composite scale",
                            React.createElement("select", { value: composite.scale, onChange: (event) => compositeChange(index, { scale: event.currentTarget.value }) },
                                React.createElement("option", { value: "native" }, "Native item scale"),
                                React.createElement("option", { value: "normalized" }, "Normalized 0\u2013100 (explicitly labelled)"))),
                        React.createElement("label", null,
                            "Composite unit",
                            React.createElement("input", { required: true, value: composite.unit, onChange: (event) => compositeChange(index, { unit: event.currentTarget.value }) })),
                        React.createElement("label", null,
                            "Favorable direction",
                            React.createElement("select", { value: composite.direction, onChange: (event) => compositeChange(index, { direction: event.currentTarget.value }) },
                                React.createElement("option", { value: "higher" }, "Higher values"),
                                React.createElement("option", { value: "lower" }, "Lower values"))),
                        composite.item_keys.map(key => React.createElement("label", { key: key },
                            "Weight \u00B7 ",
                            items.find(item => item.key === key)?.label ?? key,
                            React.createElement("input", { type: "number", min: "0.000001", step: "any", required: true, value: composite.weights[key] ?? 1, onChange: (event) => compositeChange(index, { weights: { ...composite.weights, [key]: Number(event.currentTarget.value) } }) })))))),
                React.createElement("button", { className: "button secondary", type: "button", disabled: items.length < 2, onClick: () => setComposites([...composites, { key: `development_composite_${composites.length + 1}`, label: '', item_keys: items.map(item => item.key), weights: Object.fromEntries(items.map(item => [item.key, 1])), missing_policy: 'complete', minimum_answered: items.length, scale: 'native', unit: 'points', direction: 'higher' }]) }, "Add composite")),
            React.createElement("p", { className: "source-note" },
                b.organization.synthetic ? 'This definition belongs to the fictional demonstration organization.' : 'This definition belongs to your organization.',
                " New versions retain prior definitions and their measurement history."),
            React.createElement(GrowthActionStatus, { action: action }),
            React.createElement("button", { className: "button", disabled: action.busy }, "Save definition for review")));
}
function GrowthDataWorkspace({ b, definitions, waves, onResults }) {
    const s = useStore(), batches = useQuery(growthBase + '/imports', s.refreshTick), [selected, setSelected] = React.useState(''), [showWave, setShowWave] = React.useState(false);
    const summary = (batches.data ?? []).find(batch => batch.id === selected) ?? batches.data?.[0];
    const detail = useQuery(summary ? `${growthBase}/imports/${summary.id}` : null, s.refreshTick), batch = detail.data ?? summary;
    const definition = definitions.find(item => item.id === batch?.definition_id), wave = waves.find(item => item.id === batch?.wave_id);
    const approved = definitions.filter(item => item.state === 'approved');
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Collect once. Review before release."),
                React.createElement("p", null, "Measurement waves record the collection dates. Stage an export, inspect privacy-screened aggregates and publish through an independent reviewer.")),
            growthEditors.includes(b.user.role) && React.createElement("button", { className: "button secondary", onClick: () => setShowWave(!showWave) }, showWave ? 'Close wave form' : 'Create measurement wave')),
        showWave && React.createElement(WaveForm, { definitions: approved, b: b, onSaved: () => setShowWave(false) }),
        !approved.length && React.createElement("div", { className: "inline-note amber" }, "Approve a versioned measure definition before creating waves or importing measurements. The existing custom dimension remains available in Results & coverage."),
        growthEditors.includes(b.user.role) && approved.length > 0 && React.createElement(ImportForm, { b: b, definitions: approved, waves: waves, batches: batches.data ?? [], onSaved: saved => setSelected(saved.id) }),
        React.createElement(GrowthPanel, { title: "Measurement wave register", action: React.createElement(GrowthBadge, null,
                waves.length,
                " waves") },
            React.createElement(DataTable, { rows: waves.map(item => ({ ...item, instrument: definitions.find(definition => definition.id === item.definition_id)?.label ?? 'Authorized definition' })), summary: "Collection windows and instrument versions", columns: [{ key: 'label', label: 'Wave' }, { key: 'instrument', label: 'Instrument' }, { key: 'start_date', label: 'Collection opens' }, { key: 'end_date', label: 'Collection closes' }, { key: 'reporting_period', label: 'Reporting quarter' }, { key: 'id', label: 'Wave reference' }] }),
            !waves.length && React.createElement("p", { className: "muted" }, "No new measurement waves have been registered.")),
        React.createElement(GrowthError, { message: batches.error ?? detail.error }),
        React.createElement("div", { className: "growth-record-layout" },
            React.createElement(GrowthPanel, { title: "Import register", action: React.createElement(GrowthBadge, null,
                    batches.data?.length ?? 0,
                    " batches") }, batches.loading && !batches.data ? React.createElement("p", { role: "status" }, "Loading import records\u2026") : batches.data?.length ? React.createElement("div", { className: "growth-record-list" }, batches.data.map(item => React.createElement("button", { type: "button", key: item.id, "aria-pressed": batch?.id === item.id, onClick: () => setSelected(item.id) },
                React.createElement("span", null,
                    React.createElement("strong", null, item.source_name),
                    React.createElement("small", null,
                        waves.find(wave => wave.id === item.wave_id)?.label ?? 'Measurement wave',
                        " \u00B7 ",
                        growthHuman(item.profile))),
                React.createElement(GrowthBadge, { status: item.status })))) : React.createElement(GrowthEmpty, { title: "No staged imports" }, "Upload a CSV, Excel workbook or JSON rows using an approved measurement definition.")),
            batch && React.createElement(GrowthPanel, { title: batch.source_name, eyebrow: "PUBLICATION REVIEW", action: React.createElement(GrowthBadge, { status: batch.status }) },
                React.createElement("div", { className: "growth-publish-steps", "aria-label": "Import progress" },
                    React.createElement("span", { className: "done" },
                        React.createElement("b", null, "1"),
                        " Staged"),
                    React.createElement("span", { className: "done" },
                        React.createElement("b", null, "2"),
                        " Validated"),
                    React.createElement("span", { className: batch.status === 'published' ? 'done' : '' },
                        React.createElement("b", null, "3"),
                        " Independently reviewed")),
                React.createElement("dl", { className: "growth-facts" },
                    React.createElement("div", null,
                        React.createElement("dt", null, "Instrument"),
                        React.createElement("dd", null,
                            definition?.label ?? 'Authorized definition',
                            " \u00B7 Version ",
                            definition?.version ?? 'recorded')),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Wave"),
                        React.createElement("dd", null, wave?.label ?? 'Recorded collection window')),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Source layout"),
                        React.createElement("dd", null, batch.profile === 'respondent' ? 'Respondent item records' : 'Aggregated team measures')),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Scoring version"),
                        React.createElement("dd", null, batch.scorer_version))),
                React.createElement("div", { className: "growth-mini-stats" }, [['Source rows', batch.report.received_rows], ['Released cells', batch.report.released_cells], ['Protected cells', batch.report.protected_cells], ['Missing cells', batch.report.missing_cells]].map(([label, value]) => React.createElement("div", { key: String(label) },
                    React.createElement("strong", null, value ?? '—'),
                    React.createElement("span", null, label)))),
                React.createElement("h3", null, "Privacy-screened preview"),
                React.createElement("p", { className: "source-note" }, "Protected cells display no values or contributor counts. Respondent identifiers are never shown here."),
                React.createElement(DataTable, { rows: (batch.report.preview ?? []).map((row) => ({ ...row, team: growthTeamName(b, row.team_id), measure: definition?.items.find(item => item.key === row.item_key)?.label ?? definition?.composites.find(item => item.key === row.item_key)?.label ?? row.item_key, status: growthHuman(row.status) })), expanded: true, summary: "Eligible preview values and response coverage", columns: [{ key: 'team', label: 'Team' }, { key: 'measure', label: 'Measure' }, { key: 'native_mean', label: 'Native mean' }, { key: 'valid_n', label: 'Valid n' }, { key: 'responded_n', label: 'Responded n' }, { key: 'eligible_n', label: 'Eligible n' }, { key: 'unscored_n', label: 'Unscored n' }, { key: 'missing_n', label: 'Missing n' }, { key: 'status', label: 'Status' }] }),
                batch.report.preview?.length >= 50 && React.createElement("p", { className: "source-note" }, "The preview shows up to 50 privacy-screened cells. Published results retain the complete eligible dataset."),
                batch.report.errors?.length > 0 && React.createElement("div", { className: "error-box" },
                    React.createElement(ReadableValue, { value: batch.report.errors })),
                React.createElement("details", { className: "growth-lineage" },
                    React.createElement("summary", null, "Source identity and corrections"),
                    React.createElement("dl", { className: "plain-details" },
                        React.createElement("dt", null, "Source digest"),
                        React.createElement("dd", { className: "growth-reference" }, batch.source_sha256),
                        React.createElement("dt", null, "Approved definition digest"),
                        React.createElement("dd", { className: "growth-reference" }, batch.definition_hash),
                        React.createElement("dt", null, "Import identifier"),
                        React.createElement("dd", { className: "growth-reference" }, batch.id),
                        batch.supersedes_id && React.createElement(React.Fragment, null,
                            React.createElement("dt", null, "Corrects prior import"),
                            React.createElement("dd", { className: "growth-reference" }, batch.supersedes_id))),
                    React.createElement("p", null, "A digest identifies the uploaded content. The review also checks its authorization, meaning and coverage.")),
                batch.review_note && React.createElement("p", { className: "source-note" },
                    "Independent review: ",
                    batch.review_note),
                ['staged', 'validated', 'pending', 'draft'].includes(batch.status) && React.createElement(GrowthReviewForm, { key: batch.id, b: b, record: batch, path: `${growthBase}/imports/${batch.id}/review`, label: "Review and publish eligible measurements" }),
                batch.status === 'published' && definition && React.createElement("button", { className: "button", onClick: () => onResults(`${definition.id}::${definition.items[0].key}`) }, "Open published growth results"))));
}
function WaveForm({ definitions, b, onSaved }) {
    const action = useGrowthAction(), [form, setForm] = React.useState({ definition_id: definitions[0]?.id ?? '', label: '', start_date: '', end_date: '', reporting_period: '' });
    const change = (patch) => setForm(previous => ({ ...previous, ...patch }));
    return React.createElement(GrowthPanel, { title: "Register a measurement wave" },
        React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); void action.run(async () => { await post(growthBase + '/waves', { ...form, reporting_period: form.reporting_period || null }); onSaved(); }, 'Measurement wave registered.'); } },
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Approved instrument version",
                    React.createElement("select", { required: true, value: form.definition_id, onChange: (event) => change({ definition_id: event.currentTarget.value }) },
                        React.createElement("option", { value: "" }, "Choose an approved definition"),
                        definitions.map(item => React.createElement("option", { key: item.id, value: item.id },
                            item.label,
                            " \u00B7 v",
                            item.version)))),
                React.createElement("label", null,
                    "Wave name",
                    React.createElement("input", { required: true, minLength: 3, maxLength: 120, value: form.label, onChange: (event) => change({ label: event.currentTarget.value }), placeholder: "Development pilot \u00B7 baseline 1" })),
                React.createElement("label", null,
                    "Collection start",
                    React.createElement("input", { type: "date", required: true, value: form.start_date, onChange: (event) => change({ start_date: event.currentTarget.value }) })),
                React.createElement("label", null,
                    "Collection end",
                    React.createElement("input", { type: "date", required: true, min: form.start_date, value: form.end_date, onChange: (event) => change({ end_date: event.currentTarget.value }) })),
                React.createElement("label", null,
                    "Reporting quarter ",
                    React.createElement("span", { className: "muted" }, "(optional)"),
                    React.createElement("select", { value: form.reporting_period, onChange: (event) => change({ reporting_period: event.currentTarget.value }) },
                        React.createElement("option", { value: "" }, "Use the dated wave only"),
                        b.periods.map(item => React.createElement("option", { key: item.id, value: item.id }, item.id))),
                    React.createElement("small", null, "The collection window must fit entirely within the selected quarter."))),
            React.createElement(GrowthActionStatus, { action: action }),
            React.createElement("button", { className: "button", disabled: action.busy || !form.definition_id }, "Save measurement wave")));
}
function saveTemplate(profile) {
    const headers = profile === 'respondent' ? 'team_id,respondent_id,item_key,value,eligible_n' : 'team_id,item_key,native_mean,eligible_n,responded_n,valid_n,unscored_n,missing_n';
    const url = URL.createObjectURL(new Blob([headers + '\n'], { type: 'text/csv;charset=utf-8' })), link = document.createElement('a');
    link.href = url;
    link.download = `growth-${profile}-template.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function ImportForm({ b, definitions, waves, batches, onSaved }) {
    const action = useGrowthAction(), [definitionId, setDefinition] = React.useState(definitions[0]?.id ?? ''), [waveId, setWave] = React.useState(''), [profile, setProfile] = React.useState('aggregate'), [mode, setMode] = React.useState('file');
    const [file, setFile] = React.useState(null), [json, setJson] = React.useState(''), [sourceName, setSourceName] = React.useState(''), [scoring, setScoring] = React.useState(''), [supersedes, setSupersedes] = React.useState('');
    const definition = definitions.find(item => item.id === definitionId) ?? definitions[0], availableWaves = waves.filter(wave => wave.definition_id === definition?.id), chosenWave = availableWaves.find(wave => wave.id === waveId) ?? availableWaves[0];
    async function stage() {
        if (!definition || !chosenWave)
            throw new Error('Choose an approved definition and a measurement wave first.');
        if (mode === 'file' && !file)
            throw new Error('Choose the CSV, Excel or JSON file to stage.');
        if (file && file.size > 5_000_000)
            throw new Error('Choose an export smaller than 5 MB.');
        const metadata = { definition_id: definition.id, wave_id: chosenWave.id, profile, source_name: sourceName.trim() || file?.name || 'Growth measurement import', ...(supersedes ? { supersedes_id: supersedes } : {}), ...(scoring.trim() ? { scoring_evidence: scoring.trim() } : {}) };
        let saved;
        if (mode === 'json' || file?.name.toLowerCase().endsWith('.json')) {
            let parsed;
            try {
                parsed = JSON.parse(mode === 'json' ? json : await file.text());
            }
            catch {
                throw new Error('Enter valid JSON: an array of rows or an object containing a rows array.');
            }
            const rows = Array.isArray(parsed) ? parsed : parsed?.rows;
            if (!Array.isArray(rows) || !rows.length)
                throw new Error('Provide at least one measurement row in a JSON array.');
            saved = await post(growthBase + '/imports', { ...metadata, rows });
        }
        else {
            const body = new FormData();
            body.append('file', file);
            Object.entries(metadata).forEach(([key, value]) => body.append(key, value));
            saved = await api(growthBase + '/imports/upload', { method: 'POST', body });
        }
        onSaved(saved);
    }
    return React.createElement(GrowthPanel, { title: "Stage growth measurements", eyebrow: "CSV \u00B7 EXCEL \u00B7 JSON" },
        React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); void action.run(stage, 'Import validated. Inspect the preview and ask an independent reviewer to publish it.'); } },
            b.organization.synthetic && React.createElement("p", { className: "inline-note amber" }, "Use fictional measurements in this demonstration organization."),
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Approved instrument",
                    React.createElement("select", { required: true, value: definition?.id ?? '', onChange: (event) => { setDefinition(event.currentTarget.value); setWave(''); setSupersedes(''); } }, definitions.map(item => React.createElement("option", { key: item.id, value: item.id },
                        item.label,
                        " \u00B7 v",
                        item.version)))),
                React.createElement("label", null,
                    "Measurement wave",
                    React.createElement("select", { required: true, value: chosenWave?.id ?? '', onChange: (event) => { setWave(event.currentTarget.value); setSupersedes(''); } },
                        React.createElement("option", { value: "" }, "Choose a wave"),
                        availableWaves.map(wave => React.createElement("option", { key: wave.id, value: wave.id }, wave.label))),
                    !availableWaves.length && React.createElement("small", null, "Create a measurement wave for this definition first.")),
                React.createElement("label", null,
                    "Source layout",
                    React.createElement("select", { value: profile, onChange: (event) => setProfile(event.currentTarget.value) },
                        React.createElement("option", { value: "aggregate" }, "One aggregate per team and item"),
                        React.createElement("option", { value: "respondent" }, "One respondent, item and response per row"))),
                React.createElement("label", null,
                    "Input method",
                    React.createElement("select", { value: mode, onChange: (event) => setMode(event.currentTarget.value) },
                        React.createElement("option", { value: "file" }, "Upload CSV, Excel or JSON"),
                        React.createElement("option", { value: "json" }, "Paste JSON rows"))),
                React.createElement("label", { className: "growth-span" },
                    "Source name or export reference",
                    React.createElement("input", { required: true, value: sourceName, onChange: (event) => setSourceName(event.currentTarget.value), placeholder: "Authorized development survey export \u00B7 collection date" }))),
            mode === 'file' ? React.createElement("label", { className: "growth-file-drop" },
                "Measurement export",
                React.createElement("input", { type: "file", required: true, accept: ".csv,.xlsx,.json,text/csv,application/json,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", onChange: (event) => { const selected = event.currentTarget.files?.[0] ?? null; setFile(selected); if (selected && !sourceName)
                        setSourceName(selected.name); } }),
                React.createElement("small", null, "Up to 5 MB. Excel exports must have a single data sheet. Column names follow the selected layout.")) : React.createElement("label", null,
                "Measurement rows (JSON)",
                React.createElement("textarea", { className: "json-editor", rows: 10, required: true, spellCheck: false, value: json, onChange: (event) => setJson(event.currentTarget.value), placeholder: profile === 'aggregate' ? '[{"team_id":"…","item_key":"…","native_mean":3.6,"eligible_n":30,"responded_n":25,"valid_n":22,"unscored_n":2,"missing_n":1}]' : '[{"team_id":"…","respondent_id":"anonymous-code","item_key":"…","value":4,"eligible_n":30}]' })),
            React.createElement("details", { className: "growth-import-help" },
                React.createElement("summary", null, "File columns and scoring rules"),
                React.createElement("p", null, profile === 'aggregate' ? 'Aggregate counts must reconcile: responded = valid + unscored + missing. Native means must use the approved scoring rules.' : 'Use pseudonymous respondent codes and the exact approved item keys. Blank or null values are missing; approved N/A labels are unscored. The server aggregates and privacy-screens the responses.'),
                React.createElement("p", null,
                    React.createElement("strong", null, "Approved item keys:"),
                    " ",
                    definition?.items.map(item => item.key).join(', ')),
                !!definition?.composites.length && React.createElement("p", null,
                    React.createElement("strong", null, "Composite keys:"),
                    " ",
                    definition.composites.map(item => item.key).join(', ')),
                React.createElement("button", { type: "button", className: "button secondary", onClick: () => saveTemplate(profile) }, "Download empty CSV template"),
                React.createElement(DataTable, { rows: b.teams.map(team => ({ team: team.name, team_id: team.id })), summary: "Authorized team identifiers", columns: [{ key: 'team', label: 'Team' }, { key: 'team_id', label: 'Identifier for import' }] })),
            profile === 'aggregate' && !!definition?.composites.length && React.createElement("label", null,
                "Composite scoring evidence",
                React.createElement("textarea", { minLength: 12, value: scoring, onChange: (event) => setScoring(event.currentTarget.value), placeholder: "Required when importing composite aggregates: document how item weights, missing answers and scale rules were applied." })),
            React.createElement("label", null,
                "Correct a published import ",
                React.createElement("span", { className: "muted" }, "(optional)"),
                React.createElement("select", { value: supersedes, onChange: (event) => setSupersedes(event.currentTarget.value) },
                    React.createElement("option", { value: "" }, "New source import"),
                    batches.filter(batch => batch.definition_id === definition?.id && batch.wave_id === chosenWave?.id && batch.status === 'published').map(batch => React.createElement("option", { key: batch.id, value: batch.id }, batch.source_name))),
                React.createElement("small", null, "A correction creates a reviewed version and keeps the prior source lineage.")),
            React.createElement(GrowthActionStatus, { action: action }),
            React.createElement("button", { className: "button", disabled: action.busy || !chosenWave }, "Validate and stage measurements")));
}
function MeasurementWindows({ b, measure, waves, plan, onChange }) {
    const useWaves = !!measure?.definition_id, options = useWaves ? waves.filter(wave => wave.definition_id === measure?.definition_id).sort((a, b) => a.start_date.localeCompare(b.start_date)) : b.periods;
    return React.createElement(React.Fragment, null,
        ['baseline', 'followup'].map(phase => { const key = useWaves ? `${phase}_wave_ids` : `${phase}_periods`, label = phase === 'baseline' ? 'Baseline' : 'Follow-up'; return React.createElement("label", { key: key },
            label,
            " ",
            useWaves ? 'waves' : 'quarters',
            React.createElement("select", { multiple: true, required: true, size: Math.min(5, Math.max(3, options.length)), value: plan[key] ?? [], onChange: (event) => onChange({ [key]: growthSelectedValues(event), ...(useWaves ? { baseline_periods: [], followup_periods: [] } : { baseline_wave_ids: [], followup_wave_ids: [] }) }) }, options.map((item) => React.createElement("option", { key: item.id, value: item.id }, useWaves ? `${item.label} · ${growthShortDate(item.end_date)}` : item.id))),
            React.createElement("small", null,
                phase === 'baseline' ? 'Complete baseline collection before the intervention starts.' : 'Collect follow-up after the intervention ends.',
                " Hold Ctrl / Command to select multiple ",
                useWaves ? 'waves' : 'quarters',
                ".")); }),
        useWaves && !options.length && React.createElement("p", { className: "inline-note amber growth-span" }, "Create baseline and follow-up waves for this approved definition in Growth \u2192 Waves & imports."));
}
function TargetFields({ measure, target, onChange, required = false }) {
    const enabled = required || !!target, unit = measure?.unit ?? target?.unit ?? 'points', value = target ?? { value: 0, unit, direction: measure?.direction ?? 'higher', basis: 'observed_change', rationale: '' };
    return React.createElement("fieldset", { className: "growth-target growth-span" },
        React.createElement("legend", null,
            "Prespecified improvement target",
            !required && ' · required before submission'),
        !required && React.createElement("label", { className: "growth-check" },
            React.createElement("input", { type: "checkbox", checked: enabled, onChange: (event) => onChange(event.currentTarget.checked ? value : null) }),
            " Include the target now (a saved draft may omit it)"),
        enabled && React.createElement(React.Fragment, null,
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Improvement magnitude (",
                    unit,
                    ")",
                    React.createElement("input", { required: true, type: "number", min: "0", step: "any", value: value.value, onChange: (event) => onChange({ ...value, value: Number(event.currentTarget.value), unit }) }),
                    React.createElement("small", null, "Use a nonnegative change magnitude in this measure\u2019s native units.")),
                React.createElement("label", null,
                    "Target basis",
                    React.createElement("select", { value: value.basis, onChange: (event) => onChange({ ...value, basis: event.currentTarget.value, unit }) },
                        React.createElement("option", { value: "observed_change" }, "Observed baseline-to-follow-up change"),
                        React.createElement("option", { value: "adjusted_effect" }, "Descriptive adjusted effect"))),
                React.createElement("label", null,
                    "Favorable direction",
                    React.createElement("select", { value: value.direction, onChange: (event) => onChange({ ...value, direction: event.currentTarget.value, unit }) },
                        React.createElement("option", { value: "higher" }, "Increase"),
                        React.createElement("option", { value: "lower" }, "Decrease"))),
                React.createElement("label", null,
                    "Metric unit",
                    React.createElement("input", { readOnly: true, value: unit }))),
            React.createElement("label", null,
                "Why this is a meaningful target",
                React.createElement("textarea", { required: true, minLength: 20, maxLength: 3000, value: value.rationale, onChange: (event) => onChange({ ...value, rationale: event.currentTarget.value, unit }), placeholder: "Explain the practical meaning, prior evidence and feasibility of this target." })),
            React.createElement("p", { className: "source-note" }, "Meeting a target describes the planned criterion. It does not prove that the intervention caused the change.")));
}
export function GrowthPlanFields({ b, plan, onChange, onProtocol }) {
    const s = useStore(), catalog = useQuery(growthBase + '/catalog', s.refreshTick), waves = useQuery(growthBase + '/waves', s.refreshTick), protocols = useQuery(growthBase + '/protocols', s.refreshTick);
    const key = growthMeasureKey(plan), measure = catalog.data?.find(item => item.id === key), isGrowth = ['custom_growth_development', 'registered_growth'].includes(plan.outcome);
    const legacy = ['absence_rate', 'engagement', 'turnover_rate', 'productivity', 'quality'];
    function choose(id) {
        const item = catalog.data?.find(measure => measure.id === id);
        if (!item) {
            onChange({ outcome: id, measure_reference: null, baseline_wave_ids: [], followup_wave_ids: [], target: null, protocol_id: null });
            return;
        }
        const next = { outcome: id === 'custom_growth_development' ? id : 'registered_growth', measure_reference: { measure_id: item.id, ...(item.definition_version ? { definition_version: item.definition_version } : {}) }, protocol_id: null, target: null, baseline_wave_ids: [], followup_wave_ids: [] };
        if (item.definition_id) {
            next.baseline_periods = [];
            next.followup_periods = [];
        }
        onChange(next);
    }
    return React.createElement(React.Fragment, null,
        React.createElement("label", null,
            "Success metric (primary outcome)",
            React.createElement("select", { value: key, onChange: (event) => choose(event.currentTarget.value) },
                React.createElement("optgroup", { label: "Established outcomes" }, legacy.map(id => React.createElement("option", { key: id, value: id }, b.metrics[id]?.label ?? growthHuman(id)))),
                React.createElement("optgroup", { label: "Registered growth measures" }, catalog.data?.map(item => React.createElement("option", { key: item.id, value: item.id },
                    item.label,
                    " \u00B7 ",
                    item.unit,
                    item.definition_id ? ` · v${item.definition_version}` : ''))),
                isGrowth && !measure && React.createElement("option", { value: key },
                    key,
                    " \u00B7 Definition unavailable")),
            catalog.error && React.createElement("small", { role: "alert" },
                "Growth definitions could not be loaded: ",
                catalog.error)),
        React.createElement(MeasurementWindows, { b: b, measure: measure, waves: waves.data ?? [], plan: plan, onChange: onChange }),
        isGrowth && React.createElement(React.Fragment, null,
            React.createElement("div", { className: "growth-span" }, measure && React.createElement(MeasureIdentity, { measure: measure })),
            key === 'custom_growth_development' && React.createElement("label", null,
                "Survey instrument ",
                React.createElement("span", { className: "muted" }, "(optional)"),
                React.createElement("select", { value: plan.measure_reference?.instrument_id ?? '', onChange: (event) => onChange({ measure_reference: { ...(plan.measure_reference ?? { measure_id: key }), instrument_id: event.currentTarget.value || null } }) },
                    React.createElement("option", { value: "" }, "Require compatible source instruments"),
                    (b.instruments ?? []).map((item) => React.createElement("option", { key: item.id, value: item.id },
                        item.name,
                        " \u00B7 ",
                        item.version)))),
            React.createElement("label", null,
                "Linked growth protocol ",
                React.createElement("span", { className: "muted" }, "(optional)"),
                React.createElement("select", { value: plan.protocol_id ?? '', onChange: (event) => {
                        const protocol = protocols.data?.find(item => item.id === event.currentTarget.value);
                        if (!protocol) {
                            onChange({ protocol_id: null });
                            return;
                        }
                        const payload = protocol.payload;
                        onChange({ protocol_id: protocol.id, measure_reference: payload.measure_reference, target: payload.target, baseline_periods: payload.baseline_periods ?? [], followup_periods: payload.followup_periods ?? [], baseline_wave_ids: payload.baseline_wave_ids ?? [], followup_wave_ids: payload.followup_wave_ids ?? [], comparison_team_ids: payload.comparison_team_ids ?? [], method: payload.design === 'pre_post' ? 'pre_post' : 'difference_in_differences', assumptions: payload.assumptions });
                        onProtocol?.(payload);
                    } },
                    React.createElement("option", { value: "" }, "No protocol linked"),
                    (protocols.data ?? []).filter(item => item.state === 'approved' && item.payload?.measure_reference?.measure_id === key).map(item => React.createElement("option", { key: item.id, value: item.id },
                        item.title ?? item.payload?.title,
                        " \u00B7 v",
                        item.version))),
                React.createElement("small", null, "Selecting a protocol copies its approved measure, target, dates, windows and comparison assignment. Changes require a new protocol version.")),
            React.createElement(TargetFields, { measure: measure, target: plan.target, onChange: target => onChange({ target }) })));
}
export function evaluationMetric(result, b) {
    const measure = result.measure ?? result.measure_definition ?? result.metric_definition ?? {};
    return { label: measure.label ?? result.outcome_label ?? b.metrics[result.outcome]?.label ?? growthHuman(result.outcome), unit: result.unit ?? measure.unit ?? b.metrics[result.outcome]?.unit ?? '', measure };
}
export function GrowthMeasureLabel({ plan, b }) {
    const growth = ['registered_growth', 'custom_growth_development'].includes(plan.outcome), s = useStore(), catalog = useQuery(growth ? growthBase + '/catalog' : null, s.refreshTick);
    const measure = catalog.data?.find(item => item.id === growthMeasureKey(plan));
    return React.createElement(React.Fragment, null, measure ? `${measure.label} · ${measure.unit}` : plan.outcome === 'custom_growth_development' ? 'Custom Growth and Development · points' : b.metrics[plan.outcome]?.label ?? growthHuman(plan.outcome));
}
export function EvaluationTrend({ result, b, team }) {
    const s = useStore(), growth = ['registered_growth', 'custom_growth_development'].includes(result.outcome), waves = useQuery(growth ? growthBase + '/waves' : null, s.refreshTick), metric = evaluationMetric(result, b);
    const rows = (result.trend ?? []).map((row) => ({ ...row, window: waves.data?.find(wave => wave.id === (row.wave_id ?? row.period))?.label ?? row.period }));
    return React.createElement(LineChart, { data: rows, series: [{ key: 'treated', label: 'Target team', unit: metric.unit }, { key: 'comparison', label: 'Comparison teams', unit: metric.unit }], title: `${metric.label} by ${growth ? 'measurement window' : 'reporting quarter'}`, scope: team, x: growth ? 'window' : 'period', sharedScale: true });
}
export function GrowthEvaluationDetails({ result }) {
    if (!['custom_growth_development', 'registered_growth'].includes(result.outcome) && !result.measure_reference && !result.measure)
        return null;
    const measure = result.measure ?? result.measure_definition ?? result.metric_definition, target = result.target_assessment ?? result.target_result ?? result.target;
    const specification = target?.target ?? target;
    const uncertainty = { not_estimated: 'Uncertainty was not estimated.', interval_at_or_above_target: 'The estimated interval is at or above the planned target.', interval_below_target: 'The estimated interval is below the planned target.', interval_crosses_target: 'The estimated interval crosses the planned target.' };
    return React.createElement("div", { className: "growth-evaluation-details" },
        measure && React.createElement("dl", { className: "growth-facts" },
            React.createElement("div", null,
                React.createElement("dt", null, "Measurement identity"),
                React.createElement("dd", null, measure.label ?? measure.id ?? result.measure_reference?.measure_id)),
            React.createElement("div", null,
                React.createElement("dt", null, "Native unit"),
                React.createElement("dd", null, result.unit ?? measure.unit ?? 'Recorded in the evaluation')),
            React.createElement("div", null,
                React.createElement("dt", null, "Definition version"),
                React.createElement("dd", null, measure.definition_version ?? result.measure_reference?.definition_version ?? 'Established custom definition')),
            React.createElement("div", null,
                React.createElement("dt", null, "Scoring version"),
                React.createElement("dd", null, measure.scoring_version ?? 'Recorded source scoring'))),
        target && React.createElement("details", { open: true, className: "growth-target-result" },
            React.createElement("summary", null, "Prespecified target assessment"),
            specification && growthIsNumber(specification.value) ? React.createElement(React.Fragment, null,
                React.createElement("dl", { className: "growth-facts" },
                    React.createElement("div", null,
                        React.createElement("dt", null, "Planned improvement"),
                        React.createElement("dd", null,
                            growthMetricValue(specification.value, specification.unit),
                            " \u00B7 ",
                            specification.direction === 'lower' ? 'decrease' : 'increase')),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Assessment basis"),
                        React.createElement("dd", null, specification.basis === 'adjusted_effect' ? 'Descriptive adjusted effect' : 'Observed baseline-to-follow-up change')),
                    target.status && React.createElement(React.Fragment, null,
                        React.createElement("div", null,
                            React.createElement("dt", null, "Result against the criterion"),
                            React.createElement("dd", null, target.meets_target === true ? 'Target criterion reached' : target.meets_target === false ? 'Target criterion not reached' : 'Not assessed · insufficient evidence')),
                        React.createElement("div", null,
                            React.createElement("dt", null, "Assessed change"),
                            React.createElement("dd", null, growthIsNumber(target.observed_value) ? growthMetricValue(target.observed_value, specification.unit) : 'No supported value released')))),
                React.createElement("p", null,
                    React.createElement("strong", null, "Target rationale:"),
                    " ",
                    specification.rationale),
                target.uncertainty && React.createElement("p", null, uncertainty[target.uncertainty] ?? growthHuman(target.uncertainty))) : React.createElement("p", null, "No target was prespecified for this historical evaluation."),
            target.notice && React.createElement("p", null, target.notice),
            React.createElement("p", { className: "source-note" }, "The target criterion, observed change and adjusted estimate answer different questions. A reached target does not establish causality.")),
        (result.source_refs?.length || result.source_lineage || result.source_provenance) && React.createElement("details", { className: "growth-lineage" },
            React.createElement("summary", null, "Measurement source lineage"),
            React.createElement(ReadableValue, { value: result.source_provenance ?? result.source_lineage ?? result.source_refs })));
}
const protocolCopy = [
    ['goal', 'Growth objective', 'Describe the specific development gap and the practical change you want to see.'],
    ['mechanism', 'How the intervention should help', 'Explain how the planned support could change access, learning or application.'],
    ['skill_definition', 'Skill or capability to develop', 'Name the observable capability and the standard used to assess it.'],
    ['delivery_plan', 'Delivery and participation plan', 'Specify activities, accountable owners, frequency and access.'],
    ['application_opportunity', 'Opportunity to apply the skill', 'Describe the work situations, time and support available for practice.'],
    ['application_evidence_rule', 'Evidence of application', 'Define what will count as applied skill, who will assess it and which source will corroborate it.'],
    ['guardrails', 'Guardrails and unintended effects', 'Specify workload, fairness, access or quality signals to monitor and response thresholds.'],
];
const designNames = { pre_post: 'Single-team before-and-after', difference_in_differences: 'Multi-team difference-in-differences', cluster_randomized: 'Randomized team trial' };
function emptyProtocol(measure) {
    return {
        title: '', goal: '', mechanism: '', skill_definition: '', delivery_plan: '', application_opportunity: '', application_evidence_rule: '', guardrails: '', design: 'pre_post',
        measure_reference: { measure_id: measure?.id ?? 'custom_growth_development', ...(measure?.definition_version ? { definition_version: measure.definition_version } : {}) },
        target: { value: 0, unit: measure?.unit ?? 'points', direction: measure?.direction ?? 'higher', basis: 'observed_change', rationale: '' },
        treated_team_ids: [], comparison_team_ids: [], baseline_periods: [], followup_periods: [], baseline_wave_ids: [], followup_wave_ids: [],
        start_date: '', end_date: '', review_date: '', assignment_document: '', comparator_rationale: '', assumptions: '', power_plan: '', missing_data_policy: 'complete_case_no_imputation', minimum_coverage_percent: 70, minimum_teams_per_arm: 4,
        manager_decision_rubric: { continue_criteria: '', adapt_criteria: '', stop_criteria: '', uncertainty_criteria: '' }, intervention_ids: [], evidence_ids: [], registration_timing: 'prospective'
    };
}
function GrowthPilotWorkspace({ b, measures, waves }) {
    const s = useStore(), action = useGrowthAction(), protocols = useQuery(growthBase + '/protocols', s.refreshTick), experiments = useQuery('/experiments', s.refreshTick);
    const [selected, setSelected] = React.useState(''), [create, setCreate] = React.useState(false), [source, setSource] = React.useState(null), [freshTrial, setFreshTrial] = React.useState(null);
    const chosen = protocols.data?.find(item => item.id === selected) ?? protocols.data?.[0], payload = chosen?.payload ?? {}, measure = measures.find(item => item.id === payload.measure_reference?.measure_id);
    const relatedTrials = (experiments.data ?? []).filter(item => [item.protocol?.growth_protocol_id, item.protocol?.protocol_id, item.result?.protocol_id, item.result?.source_provenance?.protocol_id].includes(chosen?.id));
    if (freshTrial && freshTrial._growth_protocol_id === chosen?.id && !relatedTrials.some(item => item.id === freshTrial.id))
        relatedTrials.unshift(freshTrial);
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "section-intro" },
            React.createElement("div", null,
                React.createElement("h2", null, "Agree on the test before delivery."),
                React.createElement("p", null, "Record the objective, primary measure, assignment, evidence of application and decision rules in a versioned protocol.")),
            growthProtocolEditors.includes(b.user.role) && React.createElement("button", { className: "button", onClick: () => { setSource(null); setCreate(!create); } }, create ? 'Close protocol form' : 'Create growth protocol')),
        create && React.createElement(ProtocolForm, { key: source?.id ?? 'new', b: b, measures: measures, waves: waves, source: source, onSaved: protocol => { setSelected(protocol.id); setCreate(false); } }),
        React.createElement(GrowthError, { message: protocols.error ?? experiments.error }),
        React.createElement("div", { className: "growth-record-layout" },
            React.createElement(GrowthPanel, { title: "Protocol register", action: React.createElement(GrowthBadge, null,
                    protocols.data?.length ?? 0,
                    " versions") }, protocols.data?.length ? React.createElement("div", { className: "growth-record-list" }, protocols.data.map(protocol => React.createElement("button", { key: protocol.id, type: "button", "aria-pressed": chosen?.id === protocol.id, onClick: () => { setSelected(protocol.id); setFreshTrial(null); } },
                React.createElement("span", null,
                    React.createElement("strong", null, protocol.title ?? protocol.payload?.title),
                    React.createElement("small", null,
                        "Version ",
                        protocol.version,
                        " \u00B7 ",
                        protocol.prospective ? 'Prospective' : 'Retrospective or draft')),
                React.createElement(GrowthBadge, { status: protocol.state })))) : React.createElement(GrowthEmpty, { title: "No growth protocol yet" }, "Use a protocol to make the measure, timeline and decision criteria reviewable before the pilot starts.")),
            chosen && React.createElement(GrowthPanel, { title: chosen.title ?? payload.title, eyebrow: `PROTOCOL VERSION ${chosen.version}`, action: React.createElement(GrowthBadge, { status: chosen.state }) },
                React.createElement("div", { className: "growth-protocol-meta" },
                    React.createElement(GrowthBadge, null, designNames[payload.design] ?? growthHuman(payload.design)),
                    React.createElement(GrowthBadge, { status: chosen.prospective ? 'approved' : 'draft' }, chosen.prospective ? 'Prospectively registered' : 'Not prospectively registered')),
                measure && React.createElement(MeasureIdentity, { measure: measure }),
                React.createElement("p", null, payload.goal),
                React.createElement("dl", { className: "growth-facts" },
                    React.createElement("div", null,
                        React.createElement("dt", null, "Delivery window"),
                        React.createElement("dd", null,
                            growthShortDate(payload.start_date),
                            " \u2013 ",
                            growthShortDate(payload.end_date))),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Decision review"),
                        React.createElement("dd", null, growthShortDate(payload.review_date))),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Target teams"),
                        React.createElement("dd", null, (payload.treated_team_ids ?? []).map((id) => growthTeamName(b, id)).join(', '))),
                    React.createElement("div", null,
                        React.createElement("dt", null, "Comparison teams"),
                        React.createElement("dd", null, (payload.comparison_team_ids ?? []).map((id) => growthTeamName(b, id)).join(', ') || 'No comparison arm'))),
                React.createElement("details", { className: "growth-protocol-details", open: true },
                    React.createElement("summary", null, "Delivery, learning and application"),
                    React.createElement("dl", { className: "plain-details" }, protocolCopy.slice(1).map(([key, label]) => React.createElement(React.Fragment, { key: key },
                        React.createElement("dt", null, label),
                        React.createElement("dd", null, payload[key]))))),
                React.createElement("details", { className: "growth-protocol-details" },
                    React.createElement("summary", null, "Measurement, design and missing data"),
                    React.createElement("dl", { className: "plain-details" },
                        React.createElement("dt", null, "Primary measure"),
                        React.createElement("dd", null, measure?.label ?? payload.measure_reference?.measure_id),
                        React.createElement("dt", null, "Baseline"),
                        React.createElement("dd", null, [...(payload.baseline_periods ?? []), ...(payload.baseline_wave_ids ?? []).map((id) => waves.find(wave => wave.id === id)?.label ?? id)].join(', ')),
                        React.createElement("dt", null, "Follow-up"),
                        React.createElement("dd", null, [...(payload.followup_periods ?? []), ...(payload.followup_wave_ids ?? []).map((id) => waves.find(wave => wave.id === id)?.label ?? id)].join(', ')),
                        React.createElement("dt", null, "Assignment record"),
                        React.createElement("dd", null, payload.assignment_document),
                        React.createElement("dt", null, "Comparison rationale"),
                        React.createElement("dd", null, payload.comparator_rationale),
                        React.createElement("dt", null, "Assumptions and confounders"),
                        React.createElement("dd", null, payload.assumptions),
                        React.createElement("dt", null, "Precision and sample-size plan"),
                        React.createElement("dd", null, payload.power_plan),
                        React.createElement("dt", null, "Minimum complete-team coverage per arm"),
                        React.createElement("dd", null,
                            payload.minimum_coverage_percent,
                            "%"),
                        React.createElement("dt", null, "Missing-data policy"),
                        React.createElement("dd", null, "Complete cases. No imputation.")),
                    payload.target && React.createElement(GrowthEvaluationDetails, { result: { outcome: 'registered_growth', measure, target: payload.target } })),
                React.createElement("details", { className: "growth-protocol-details" },
                    React.createElement("summary", null, "Management decision rules"),
                    React.createElement("dl", { className: "plain-details" }, Object.entries(payload.manager_decision_rubric ?? {}).map(([key, value]) => React.createElement(React.Fragment, { key: key },
                        React.createElement("dt", null, growthHuman(key)),
                        React.createElement("dd", null, String(value)))))),
                React.createElement("details", { className: "growth-lineage" },
                    React.createElement("summary", null, "Protocol sources and immutable identity"),
                    React.createElement("dl", { className: "plain-details" },
                        React.createElement("dt", null, "Protocol identifier"),
                        React.createElement("dd", { className: "growth-reference" }, chosen.id),
                        React.createElement("dt", null, "Frozen content digest"),
                        React.createElement("dd", { className: "growth-reference" }, chosen.input_hash),
                        React.createElement("dt", null, "Linked evidence"),
                        React.createElement("dd", null,
                            React.createElement(ReadableValue, { value: payload.evidence_ids })),
                        React.createElement("dt", null, "Linked interventions"),
                        React.createElement("dd", null, (payload.intervention_ids ?? []).map((id) => React.createElement("button", { key: id, className: "link", onClick: () => setState({ view: 'interventions', selectedIntervention: id }) },
                            "Open intervention ",
                            id.slice(-6)))))),
                chosen.review_note && React.createElement("p", { className: "source-note" },
                    "Independent review: ",
                    chosen.review_note),
                chosen.state === 'draft' && growthProtocolEditors.includes(b.user.role) && (chosen.creator_id === b.user.id || ['org_admin', 'platform_admin', 'hr_partner'].includes(b.user.role)) && React.createElement("button", { className: "button", disabled: action.busy, onClick: () => void action.run(() => post(`${growthBase}/protocols/${chosen.id}/submit`, { version: chosen.version }), 'Protocol submitted for independent review.') }, "Submit protocol for review"),
                chosen.state === 'submitted' && React.createElement(GrowthReviewForm, { key: chosen.id, b: b, record: chosen, path: `${growthBase}/protocols/${chosen.id}/review`, reviewBody: { version: chosen.version }, label: "Review the protocol and its source measures" }),
                React.createElement("div", { className: "button-row" },
                    growthProtocolEditors.includes(b.user.role) && (chosen.creator_id === b.user.id || ['org_admin', 'platform_admin', 'hr_partner'].includes(b.user.role)) && React.createElement("button", { className: "button secondary", onClick: () => { setSource(chosen); setCreate(true); } }, "Create revised version"),
                    chosen.state === 'approved' && payload.design !== 'pre_post' && growthEditors.includes(b.user.role) && React.createElement("button", { className: "button", disabled: action.busy, onClick: () => void action.run(async () => { const trial = await post(`${growthBase}/protocols/${chosen.id}/evaluate`); setFreshTrial({ ...trial, _growth_protocol_id: chosen.id }); }, 'Governed trial result recorded with coverage and source provenance.') }, "Run governed trial analysis"),
                    chosen.state === 'approved' && payload.design === 'pre_post' && React.createElement("button", { className: "button secondary", onClick: () => setState({ view: 'interventions' }) }, "Evaluate through the linked intervention")),
                React.createElement(GrowthActionStatus, { action: action }),
                React.createElement("p", { className: "source-note" }, "Protocol approval checks the plan. Trial results remain conditional on actual coverage, corroborated delivery and application, design assumptions and independent review."))),
        relatedTrials.map(trial => React.createElement(GovernedTrial, { key: trial.id, trial: trial, b: b })));
}
function ProtocolForm({ b, measures, waves, source, onSaved }) {
    const action = useGrowthAction(), s = useStore(), interventions = useQuery('/interventions', s.refreshTick), [form, setForm] = React.useState(source ? structuredClone(source.payload) : emptyProtocol(measures.find(item => item.id === 'custom_growth_development') ?? measures[0]));
    const measure = measures.find(item => item.id === form.measure_reference?.measure_id), update = (patch) => setForm(previous => ({ ...previous, ...patch }));
    return React.createElement(GrowthPanel, { title: source ? 'Revise the growth protocol' : 'Plan a growth pilot', eyebrow: source ? 'NEW IMMUTABLE VERSION' : 'MEASUREMENT BEFORE DELIVERY' },
        React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); void action.run(async () => { const saved = await post(source ? `${growthBase}/protocols/${source.id}/versions` : growthBase + '/protocols', form); onSaved(saved); }, 'Protocol draft saved. Review it before submitting.'); } },
            React.createElement("label", null,
                "Protocol title",
                React.createElement("input", { required: true, minLength: 8, maxLength: 160, value: form.title, onChange: (event) => update({ title: event.currentTarget.value }) })),
            React.createElement("fieldset", null,
                React.createElement("legend", null, "1 \u00B7 Objective and learning pathway"),
                protocolCopy.map(([key, label, placeholder]) => React.createElement("label", { key: key },
                    label,
                    React.createElement("textarea", { required: true, minLength: 20, maxLength: key === 'skill_definition' ? 3000 : 4000, value: form[key], onChange: (event) => update({ [key]: event.currentTarget.value }), placeholder: placeholder })))),
            React.createElement("fieldset", null,
                React.createElement("legend", null, "2 \u00B7 Primary outcome and collection windows"),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Registered growth outcome",
                        React.createElement("select", { required: true, value: form.measure_reference?.measure_id ?? '', onChange: (event) => { const item = measures.find(measure => measure.id === event.currentTarget.value); if (item)
                                update({ measure_reference: { measure_id: item.id, ...(item.definition_version ? { definition_version: item.definition_version } : {}) }, baseline_periods: [], followup_periods: [], baseline_wave_ids: [], followup_wave_ids: [], target: { ...form.target, unit: item.unit, direction: item.direction } }); } }, measures.map(item => React.createElement("option", { key: item.id, value: item.id },
                            item.label,
                            " \u00B7 ",
                            item.unit,
                            item.definition_id ? ` · v${item.definition_version}` : '')))),
                    React.createElement("label", null,
                        "Study design",
                        React.createElement("select", { value: form.design, onChange: (event) => update({ design: event.currentTarget.value, ...(event.currentTarget.value === 'pre_post' ? { treated_team_ids: form.treated_team_ids.slice(0, 1), comparison_team_ids: [] } : {}) }) }, Object.entries(designNames).map(([key, label]) => React.createElement("option", { key: key, value: key }, label)))),
                    React.createElement(MeasurementWindows, { b: b, measure: measure, waves: waves, plan: form, onChange: update })),
                React.createElement(TargetFields, { required: true, measure: measure, target: form.target, onChange: target => update({ target }) })),
            React.createElement("fieldset", null,
                React.createElement("legend", null, "3 \u00B7 Teams, delivery dates and assignment"),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Target teams",
                        React.createElement("select", { required: true, multiple: form.design !== 'pre_post', size: form.design === 'pre_post' ? 1 : 5, value: form.design === 'pre_post' ? (form.treated_team_ids[0] ?? '') : form.treated_team_ids, onChange: (event) => { const ids = growthSelectedValues(event); update({ treated_team_ids: ids, comparison_team_ids: form.comparison_team_ids.filter((id) => !ids.includes(id)) }); } },
                            form.design === 'pre_post' && React.createElement("option", { value: "" }, "Choose a target team"),
                            b.teams.map(team => React.createElement("option", { key: team.id, value: team.id }, team.name)))),
                    React.createElement("label", null,
                        "Comparison teams",
                        React.createElement("select", { multiple: true, size: 5, disabled: form.design === 'pre_post', required: form.design !== 'pre_post', value: form.comparison_team_ids, onChange: (event) => update({ comparison_team_ids: growthSelectedValues(event) }) }, b.teams.filter(team => !form.treated_team_ids.includes(team.id)).map(team => React.createElement("option", { key: team.id, value: team.id }, team.name))),
                        React.createElement("small", null, "Multi-team inference needs at least four independent teams in each arm.")),
                    React.createElement("label", null,
                        "Intervention start",
                        React.createElement("input", { type: "date", required: true, value: form.start_date, onChange: (event) => update({ start_date: event.currentTarget.value }) })),
                    React.createElement("label", null,
                        "Intervention end",
                        React.createElement("input", { type: "date", required: true, min: form.start_date, value: form.end_date, onChange: (event) => update({ end_date: event.currentTarget.value }) })),
                    React.createElement("label", null,
                        "Decision review date",
                        React.createElement("input", { type: "date", required: true, min: form.end_date, value: form.review_date, onChange: (event) => update({ review_date: event.currentTarget.value }) })),
                    React.createElement("label", null,
                        "Registration timing",
                        React.createElement("select", { value: form.registration_timing, onChange: (event) => update({ registration_timing: event.currentTarget.value }) },
                            React.createElement("option", { value: "prospective" }, "Prospective \u00B7 registered before delivery"),
                            React.createElement("option", { value: "retrospective" }, "Retrospective \u00B7 explicitly labelled replay")),
                        React.createElement("small", null, "Prospective status is verified against registration and delivery dates."))),
                React.createElement("label", null,
                    "Assignment record",
                    React.createElement("textarea", { required: true, minLength: 20, value: form.assignment_document, onChange: (event) => update({ assignment_document: event.currentTarget.value }), placeholder: "Document how teams were assigned, including any randomization process or reasons for nonrandom assignment." })),
                React.createElement("label", null,
                    "Comparison rationale",
                    React.createElement("textarea", { required: true, minLength: 20, value: form.comparator_rationale, onChange: (event) => update({ comparator_rationale: event.currentTarget.value }), placeholder: "Explain comparability and selection, or why no comparison arm is appropriate for this descriptive pilot." }))),
            React.createElement("fieldset", null,
                React.createElement("legend", null, "4 \u00B7 Evidence quality and uncertainty"),
                React.createElement("label", null,
                    "Assumptions and concurrent changes",
                    React.createElement("textarea", { required: true, minLength: 30, value: form.assumptions, onChange: (event) => update({ assumptions: event.currentTarget.value }) })),
                React.createElement("label", null,
                    "Precision and sample-size plan",
                    React.createElement("textarea", { required: true, minLength: 30, value: form.power_plan, onChange: (event) => update({ power_plan: event.currentTarget.value }), placeholder: "Explain the independent team count, expected uncertainty and what the design can reasonably detect." })),
                React.createElement("div", { className: "form-grid" },
                    React.createElement("label", null,
                        "Minimum complete teams per arm (%)",
                        React.createElement("input", { required: true, type: "number", min: "0.01", max: "100", step: "any", value: form.minimum_coverage_percent, onChange: (event) => update({ minimum_coverage_percent: Number(event.currentTarget.value) }) })),
                    React.createElement("label", null,
                        "Minimum teams per trial arm",
                        React.createElement("input", { required: true, type: "number", min: "4", max: "100", value: form.minimum_teams_per_arm, onChange: (event) => update({ minimum_teams_per_arm: Number(event.currentTarget.value) }) }))),
                React.createElement("p", { className: "inline-note" }, "Missing-data policy: use complete, privacy-released measurements. Do not impute missing outcomes. Insufficient evidence records an inconclusive result.")),
            React.createElement("fieldset", null,
                React.createElement("legend", null, "5 \u00B7 Management decision rubric"),
                [['continue_criteria', 'Continue when'], ['adapt_criteria', 'Adapt when'], ['stop_criteria', 'Stop when'], ['uncertainty_criteria', 'Collect more evidence when']].map(([key, label]) => React.createElement("label", { key: key },
                    label,
                    React.createElement("textarea", { required: true, minLength: 20, maxLength: 3000, value: form.manager_decision_rubric[key], onChange: (event) => update({ manager_decision_rubric: { ...form.manager_decision_rubric, [key]: event.currentTarget.value } }) })))),
            React.createElement("fieldset", null,
                React.createElement("legend", null, "6 \u00B7 Links to the decision loop"),
                React.createElement("label", null,
                    "Linked interventions",
                    React.createElement("select", { multiple: true, size: 4, value: form.intervention_ids, onChange: (event) => update({ intervention_ids: growthSelectedValues(event) }) }, (interventions.data ?? []).map(intervention => React.createElement("option", { key: intervention.id, value: intervention.id },
                        intervention.title,
                        " \u00B7 ",
                        growthHuman(intervention.status))))),
                React.createElement("label", null,
                    "Source evidence references",
                    React.createElement("textarea", { value: form.evidence_ids.join('\n'), onChange: (event) => update({ evidence_ids: event.currentTarget.value.split(/[\n,]/).map((id) => id.trim()).filter(Boolean) }), placeholder: "One authorized evidence reference per line" }),
                    React.createElement("small", null, "Save released measurements in Results & coverage to obtain a frozen evidence reference. Existing authorized decision evidence is also supported."))),
            React.createElement(GrowthActionStatus, { action: action }),
            React.createElement("button", { className: "button", disabled: action.busy || !measure }, "Save protocol draft")));
}
function GovernedTrial({ trial, b }) {
    const result = trial.result ?? {}, unit = result.unit ?? result.measure?.unit ?? '', interval = result.confidence_interval_95 ?? result.interval_95 ?? result.confidence_interval ?? result.ci95;
    return React.createElement(GrowthPanel, { title: trial.title, eyebrow: "GOVERNED MULTI-TEAM RESULT", action: React.createElement(GrowthBadge, { status: result.status ?? trial.state }) },
        result.status === 'inconclusive' ? React.createElement("div", { className: "inline-note amber" },
            React.createElement("strong", null, "Inconclusive \u00B7 no effect estimate released"),
            React.createElement("p", null, result.interpretation ?? result.notice ?? 'Coverage, implementation or design requirements were not met. Review the recorded limitations and collect the missing evidence.')) : React.createElement("div", { className: "growth-kpis growth-trial-kpis" },
            React.createElement("div", null,
                React.createElement("span", null, "Observed target-team change"),
                React.createElement("strong", null, growthIsNumber(result.observed_change) ? fmt(result.observed_change, 2) : 'Unavailable'),
                React.createElement("small", null,
                    unit,
                    " \u00B7 Baseline to follow-up")),
            React.createElement("div", null,
                React.createElement("span", null, "Descriptive adjusted effect"),
                React.createElement("strong", null, growthIsNumber(result.effect) ? fmt(result.effect, 2) : 'Unavailable'),
                React.createElement("small", null,
                    unit,
                    " \u00B7 ",
                    designNames[result.method ?? trial.protocol?.design] ?? growthHuman(result.method))),
            React.createElement("div", null,
                React.createElement("span", null, "Independent-team interval"),
                React.createElement("strong", null, Array.isArray(interval) ? interval.map((value) => fmt(value, 2)).join(' to ') : 'Unavailable'),
                React.createElement("small", null,
                    unit,
                    " \u00B7 ",
                    interval ? '95% interval' : 'No defensible interval released')),
            React.createElement("div", null,
                React.createElement("span", null, "Review state"),
                React.createElement("strong", { className: "growth-state-value" }, growthHuman(trial.state)),
                React.createElement("small", null, "Review records evidence checks; it does not certify efficacy."))),
        React.createElement(GrowthEvaluationDetails, { result: { ...result, outcome: 'registered_growth' } }),
        result.limitations?.length > 0 && React.createElement("ul", { className: "growth-limitations" }, result.limitations.map((text, index) => React.createElement("li", { key: index }, text))),
        React.createElement("details", { className: "growth-protocol-details" },
            React.createElement("summary", null, "Coverage, sensitivity and source provenance"),
            React.createElement(ReadableValue, { value: { coverage: result.coverage, source_provenance: result.source_provenance, pretrend_difference: result.pretrend_slope_difference, pretrend_interval: result.pretrend_interval_95, pretrend_time_unit: result.pretrend_time_unit, placebo: result.baseline_placebo, leave_one_team_out_range: result.leave_one_team_out_range } })),
        trial.review_note && React.createElement("p", { className: "source-note" },
            "Independent review: ",
            trial.review_note),
        trial.review_eligible === false && React.createElement("p", { className: "inline-note amber" }, trial.review_eligibility_reason ?? 'This result requires registered source provenance before it can be reviewed.'),
        !['reviewed', 'rejected'].includes(trial.state) && trial.review_eligible !== false && React.createElement(GrowthReviewForm, { b: b, record: trial, path: `/experiments/${trial.id}/review`, label: "Review this governed trial result" }));
}
const growthStages = {
    delivery: { label: 'Delivery & participation', description: 'Was the planned support delivered, and who had access?' },
    skill: { label: 'Skill demonstration', description: 'Did assessed participants demonstrate the defined capability?' },
    application: { label: 'Application in work', description: 'Was the capability applied in an actual work opportunity?' },
    guardrail: { label: 'Guardrails', description: 'What did the agreed workload, access or quality checks show?' },
    manager_decision: { label: 'Management decision', description: 'How did the agreed rubric inform continuing, adapting or stopping?' }
};
function GrowthDeliveryWorkspace({ b, measures, waves }) {
    const s = useStore(), protocols = useQuery(growthBase + '/protocols', s.refreshTick), [selected, setSelected] = React.useState(''), [creating, setCreating] = React.useState(false), [correction, setCorrection] = React.useState(null);
    const protocol = protocols.data?.find(item => item.id === selected) ?? protocols.data?.[0], evidence = useQuery(protocol ? `${growthBase}/protocols/${protocol.id}/evidence` : null, s.refreshTick);
    const payload = protocol?.payload ?? {}, measure = measures.find(item => item.id === payload.measure_reference?.measure_id);
    return React.createElement(React.Fragment, null,
        React.createElement(GrowthPanel, { title: "From planned activity to demonstrated application", eyebrow: "CORROBORATED EVIDENCE" },
            React.createElement("p", null, "Track delivery, learning and application as separate claims. Record aggregate counts and authorized source evidence, then ask another reviewer to verify the record."),
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Growth protocol",
                    React.createElement("select", { value: protocol?.id ?? '', onChange: (event) => { setSelected(event.currentTarget.value); setCreating(false); setCorrection(null); } },
                        React.createElement("option", { value: "" }, "Choose a protocol"),
                        (protocols.data ?? []).map(item => React.createElement("option", { key: item.id, value: item.id },
                            item.title ?? item.payload?.title,
                            " \u00B7 v",
                            item.version,
                            " \u00B7 ",
                            growthHuman(item.state))))),
                growthProtocolEditors.includes(b.user.role) && protocol?.state === 'approved' && React.createElement("div", { className: "growth-bottom" },
                    React.createElement("button", { className: "button", onClick: () => { setCorrection(null); setCreating(!creating); } }, creating ? 'Close evidence form' : 'Record delivery evidence'))),
            measure && React.createElement(MeasureIdentity, { measure: measure }),
            React.createElement(GrowthError, { message: protocols.error ?? evidence.error })),
        protocol && creating && React.createElement(DeliveryForm, { key: correction?.id ?? protocol.id, b: b, protocol: protocol, waves: waves, correction: correction, onSaved: () => { setCreating(false); setCorrection(null); } }),
        protocol ? React.createElement(React.Fragment, null,
            React.createElement("div", { className: "growth-stage-grid" }, Object.entries(growthStages).map(([key, stage]) => { const records = (evidence.data ?? []).filter(item => item.stage === key && !item.superseded), verified = records.filter(item => item.state === 'verified'); return React.createElement("section", { key: key, className: "growth-stage-card" },
                React.createElement("span", { className: "eyebrow" }, stage.label),
                React.createElement("strong", null, verified.length),
                React.createElement("span", null,
                    "verified ",
                    verified.length === 1 ? 'record' : 'records'),
                React.createElement("p", null, stage.description),
                React.createElement("small", null,
                    records.filter(item => item.state === 'pending').length,
                    " awaiting review")); })),
            evidence.loading && !evidence.data && React.createElement("p", { role: "status" }, "Loading protocol evidence\u2026"),
            evidence.data?.length ? evidence.data.map(record => React.createElement(DeliveryRecord, { key: record.id, record: record, b: b, waves: waves, onCorrect: () => { setCorrection(record); setCreating(true); } })) : React.createElement(GrowthPanel, { title: "Evidence register" },
                React.createElement(GrowthEmpty, { title: "No corroborating evidence recorded" }, "Add a source-backed delivery, skill, application or guardrail record for this protocol. Outcome improvement remains a separate measurement question."))) : React.createElement(GrowthPanel, { title: "Choose a pilot first" },
            React.createElement(GrowthEmpty, { title: "A protocol links the evidence" }, "Create a protocol in Pilot protocols to record the objective, learning pathway and planned evidence rules.")));
}
function DeliveryForm({ b, protocol, waves, correction, onSaved }) {
    const action = useGrowthAction(), plan = protocol.payload ?? {}, teams = [...new Set([...(plan.treated_team_ids ?? []), ...(plan.comparison_team_ids ?? [])])];
    const windows = [...new Set(['implementation', ...(plan.baseline_periods ?? []), ...(plan.followup_periods ?? []), ...(plan.baseline_wave_ids ?? []), ...(plan.followup_wave_ids ?? [])])];
    const [form, setForm] = React.useState(correction ? { ...structuredClone(correction.payload), team_id: correction.team_id, stage: correction.stage, window_id: correction.window_id, supersedes_id: correction.id } : { team_id: teams[0] ?? '', stage: 'delivery', window_id: 'implementation', eligible_count: 0, assessed_count: 0, achieved_count: 0, source_refs: [], source_description: '', interpretation: '', recorded_on: '', minutes_spent: null });
    const update = (patch) => setForm(previous => ({ ...previous, ...patch }));
    return React.createElement(GrowthPanel, { title: correction ? 'Correct the evidence with a new record' : 'Record implementation evidence', eyebrow: "AGGREGATE COUNTS \u00B7 INDEPENDENT VERIFICATION" },
        React.createElement("form", { className: "form-stack", onSubmit: (event) => { event.preventDefault(); void action.run(async () => { await post(`${growthBase}/protocols/${protocol.id}/evidence`, form); onSaved(); }, 'Evidence recorded for independent verification.'); } },
            React.createElement("div", { className: "form-grid" },
                React.createElement("label", null,
                    "Team",
                    React.createElement("select", { required: true, disabled: !!correction, value: form.team_id, onChange: (event) => update({ team_id: event.currentTarget.value }) }, teams.map(id => React.createElement("option", { key: id, value: id }, growthTeamName(b, id))))),
                React.createElement("label", null,
                    "Evidence stage",
                    React.createElement("select", { disabled: !!correction, value: form.stage, onChange: (event) => update({ stage: event.currentTarget.value }) }, Object.entries(growthStages).map(([key, item]) => React.createElement("option", { key: key, value: key }, item.label)))),
                React.createElement("label", null,
                    "Measurement window",
                    React.createElement("select", { disabled: !!correction, value: form.window_id, onChange: (event) => update({ window_id: event.currentTarget.value }) }, windows.map(id => React.createElement("option", { key: id, value: id }, id === 'implementation' ? 'Implementation period' : waves.find(wave => wave.id === id)?.label ?? id)))),
                React.createElement("label", null,
                    "Date recorded",
                    React.createElement("input", { type: "date", required: true, value: form.recorded_on, onChange: (event) => update({ recorded_on: event.currentTarget.value }) })),
                React.createElement("label", null,
                    "Eligible participants",
                    React.createElement("input", { required: true, type: "number", min: "0", max: "1000000", value: form.eligible_count ?? '', onChange: (event) => update({ eligible_count: Number(event.currentTarget.value) }) })),
                React.createElement("label", null,
                    "Participants assessed",
                    React.createElement("input", { required: true, type: "number", min: "0", max: form.eligible_count ?? 1000000, value: form.assessed_count ?? '', onChange: (event) => update({ assessed_count: Number(event.currentTarget.value) }) })),
                React.createElement("label", null,
                    "Participants meeting the stage criterion",
                    React.createElement("input", { required: true, type: "number", min: "0", max: form.assessed_count ?? 1000000, value: form.achieved_count ?? '', onChange: (event) => update({ achieved_count: Number(event.currentTarget.value) }) })),
                React.createElement("label", null,
                    "Total minutes spent ",
                    React.createElement("span", { className: "muted" }, "(optional)"),
                    React.createElement("input", { type: "number", min: "0", step: "any", value: form.minutes_spent ?? '', onChange: (event) => update({ minutes_spent: event.currentTarget.value === '' ? null : Number(event.currentTarget.value) }) }))),
            React.createElement("label", null,
                "Authorized source evidence references",
                React.createElement("textarea", { required: true, value: (form.source_refs ?? []).join('\n'), onChange: (event) => update({ source_refs: event.currentTarget.value.split(/[\n,]/).map((id) => id.trim()).filter(Boolean) }), placeholder: "One evidence identifier per line" }),
                React.createElement("small", null, "Use existing authorized evidence records. Record the specific delivery or assessment source in the description; a source identifier alone does not prove implementation.")),
            React.createElement("label", null,
                "Source and assessment procedure",
                React.createElement("textarea", { required: true, minLength: 20, maxLength: 4000, value: form.source_description ?? '', onChange: (event) => update({ source_description: event.currentTarget.value }), placeholder: "Name the source, assessor, timing, criterion and how these counts were corroborated." })),
            React.createElement("label", null,
                "Interpretation and limitations",
                React.createElement("textarea", { required: true, minLength: 20, maxLength: 4000, value: form.interpretation ?? '', onChange: (event) => update({ interpretation: event.currentTarget.value }), placeholder: "Explain what the evidence supports, gaps in access or assessment, and the next action." })),
            React.createElement("p", { className: "source-note" }, "Small participant groups are protected. Completion and application counts are implementation evidence; they are not estimates of causal impact."),
            React.createElement(GrowthActionStatus, { action: action }),
            React.createElement("button", { className: "button", disabled: action.busy }, "Save evidence for review")));
}
function DeliveryRecord({ record, b, waves, onCorrect }) {
    const data = record.payload ?? {}, protectedCell = record.release_status === 'protected';
    return React.createElement(GrowthPanel, { title: growthStages[record.stage]?.label ?? growthHuman(record.stage), eyebrow: `${growthTeamName(b, record.team_id)} · ${record.window_id === 'implementation' ? 'IMPLEMENTATION' : waves.find(wave => wave.id === record.window_id)?.label ?? record.window_id}`, action: React.createElement(GrowthBadge, { status: record.state }) },
        protectedCell ? React.createElement("div", { className: "inline-note amber" },
            React.createElement("strong", null, "Protected participant group"),
            React.createElement("p", null, "Counts and rates are withheld. The evidence record retains its review and source lineage.")) : React.createElement("div", { className: "growth-mini-stats" }, [['Eligible', data.eligible_count], ['Assessed', data.assessed_count], ['Met the criterion', data.achieved_count], ['Assessment coverage', growthIsNumber(record.coverage_percent) ? `${fmt(record.coverage_percent)}%` : null]].map(([label, value]) => React.createElement("div", { key: String(label) },
            React.createElement("strong", null, value ?? '—'),
            React.createElement("span", null, label)))),
        !protectedCell && React.createElement(React.Fragment, null,
            React.createElement("h3", null, "Source and assessment"),
            React.createElement("p", null, data.source_description),
            React.createElement("h3", null, "Interpretation"),
            React.createElement("p", null, data.interpretation)),
        record.superseded && React.createElement("p", { className: "inline-note" }, "A newer correction replaces this record in current evidence summaries."),
        React.createElement("p", { className: "source-note" },
            "Recorded ",
            data.recorded_on ?? 'date unavailable',
            growthIsNumber(data.minutes_spent) && !protectedCell ? ` · ${fmt(data.minutes_spent, 0)} minutes recorded` : ''),
        React.createElement("details", { className: "growth-lineage" },
            React.createElement("summary", null, "Evidence lineage and source snapshot"),
            React.createElement(ReadableValue, { value: { source_references: data.source_refs, source_snapshot: record.source_snapshot, record_id: record.id, version: record.version, content_hash: record.input_hash, supersedes_id: record.supersedes_id } })),
        record.review_note && React.createElement("p", { className: "source-note" },
            "Independent review: ",
            record.review_note),
        record.state === 'pending' && !record.superseded && React.createElement(GrowthReviewForm, { b: b, record: record, path: `${growthBase}/evidence/${record.id}/review`, reviewBody: { version: record.version }, label: "Verify the stage claim and its sources" }),
        growthProtocolEditors.includes(b.user.role) && !record.superseded && React.createElement("button", { className: "button secondary", onClick: onCorrect }, "Record a correction"));
}
//# sourceMappingURL=growth.js.map