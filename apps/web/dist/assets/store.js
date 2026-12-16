const initial = { view: 'overview', context: { period: '2026-Q3', team_ids: [], department_id: null, unit_id: null, intervention_id: null, revision: 0 }, beforeAgent: null, result: null, proposal: null, selectedIntervention: null, selectedEvaluation: null, selectedInsight: null, learningEvaluation: null, evidence: null, onboardingContext: null, questionRequest: null, toast: null, refreshTick: 0 };
let state = structuredClone(initial);
let nextQuestionId = 0;
const listeners = new Set();
export const getState = () => state;
export function setState(patch) { state = { ...state, ...patch }; listeners.forEach(f => f()); }
export function useStore() { return React.useSyncExternalStore(cb => { listeners.add(cb); return () => listeners.delete(cb); }, getState); }
export function filters(patch) { setState({ context: { ...state.context, ...patch, revision: state.context.revision + 1 } }); }
export function resetFilters() { filters({ team_ids: [], department_id: null, unit_id: null, intervention_id: null }); setState({ beforeAgent: null, result: null }); }
export function restoreFilters() { if (state.beforeAgent) {
    setState({ context: { ...state.beforeAgent, revision: state.context.revision + 1 }, beforeAgent: null, result: null });
} }
export function applyAgent(result) {
    if (result.context.revision !== state.context.revision) {
        setState({ toast: 'The answer is available, but your filters changed while it was running. No stale chart changes were applied.' });
        return false;
    }
    if (result.growth_context) {
        setState({ result, view: 'growth' });
        return true;
    }
    if (result.dashboard_context || result.clarification || result.intent === 'guidance' || result.intent === 'onboarding' || result.intent === 'abstain') {
        setState({ result });
        return true;
    }
    setState({ beforeAgent: state.beforeAgent ?? structuredClone(state.context), result, context: { ...result.visualization_plan.filters, revision: state.context.revision + 1 } });
    if (result.intent === 'attention' || result.intent === 'recommendation')
        setState({ view: 'teams' });
    else if (result.intent === 'association' || result.intent === 'quadrant')
        setState({ view: 'analytics' });
    else if (result.intent === 'feedback')
        setState({ view: 'feedback' });
    else if (result.intent === 'evaluation')
        setState({ view: 'impact', selectedEvaluation: null, learningEvaluation: null });
    else if (result.intent === 'learning')
        setState({ view: 'impact' });
    else if (result.intent === 'accountability')
        setState({ view: 'reporting' });
    else if (result.intent === 'growth')
        setState({ view: 'growth' });
    return true;
}
export function focusAssistant() { setState({ questionRequest: { id: ++nextQuestionId, focus: true } }); }
export function askQuestion(text, draft = false) { setState({ questionRequest: { id: ++nextQuestionId, text, draft } }); }
export function askGrowth(text, scope) {
    if (scope.team_ids)
        filters({ team_ids: scope.team_ids });
    setState({ questionRequest: { id: ++nextQuestionId, text, growth: { measure_id: scope.measure_id, wave_ids: scope.wave_ids, filters: state.context } } });
}
export function askDashboard(item) {
    setState({ questionRequest: { id: ++nextQuestionId, dashboard: { ...item, filters: state.context } } });
}
export function refresh() { setState({ refreshTick: state.refreshTick + 1 }); }
export function toast(message) { setState({ toast: message }); }
export function clearStore() { state = structuredClone(initial); listeners.forEach(f => f()); }
export function query(context) {
    const q = new URLSearchParams({ period: context.period });
    if (context.team_ids.length)
        q.set('team_ids', context.team_ids.join(','));
    if (context.department_id)
        q.set('department_id', context.department_id);
    if (context.unit_id)
        q.set('unit_id', context.unit_id);
    return q.toString();
}
//# sourceMappingURL=store.js.map