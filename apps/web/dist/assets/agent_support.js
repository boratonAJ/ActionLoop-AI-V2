import { download } from './api.js';
function timeLabel(value) { if (!value)
    return 'Not recorded'; const d = new Date(value); return Number.isFinite(d.getTime()) ? d.toLocaleString() : value; }
export function LiveIssue({ issue }) {
    return React.createElement("div", { className: "live-issue", "data-testid": "stored-live-issue" },
        React.createElement("strong", null, issue.code),
        React.createElement("p", null, issue.operator_action),
        React.createElement("p", { className: "muted" },
            "Reference: ",
            React.createElement("code", null, issue.diagnostic_id)),
        (issue.contract_field || issue.contract_rule) && React.createElement("p", { className: "muted" },
            "Field: ",
            issue.contract_field ?? 'not supplied',
            " \u00B7 Rule: ",
            issue.contract_rule ?? 'not supplied',
            issue.contract_passage_index !== undefined ? ` · Passage index: ${issue.contract_passage_index}` : ''),
        React.createElement("small", null, "No intervention was executed. Invalid live wording is not displayed or retained in this history."));
}
export function LiveStatusPanel({ value, loading, error, expanded, onExpanded, onRefresh, selected }) {
    const latest = value?.last_attempt;
    const stateLabel = !latest ? 'No recorded live attempt' : latest.state === 'success' ? 'Last live answer accepted' : latest.state === 'skipped' ? 'Last live request skipped' : latest.state === 'blocked' ? 'Last live request blocked' : 'Last live attempt failed';
    return React.createElement("section", { className: "live-status-panel", "aria-label": "Saved live AI status", "data-testid": "live-status-panel" },
        React.createElement("button", { type: "button", className: "live-status-heading", "aria-expanded": expanded, onClick: () => onExpanded(!expanded) },
            React.createElement("span", null, stateLabel),
            React.createElement("span", { "aria-hidden": "true" }, expanded ? '−' : '+')),
        React.createElement("small", null,
            selected ? (value?.model_mode === 'mock' ? 'Offline preview requested' : 'Live model requested') : 'Local analytics selected',
            " \u00B7 Saved status"),
        expanded && React.createElement("div", { className: "live-status-content" },
            React.createElement("p", null, "Send a supported question with the model option selected to request a presentation of the calculated evidence."),
            loading && React.createElement("p", { role: "status" }, "Loading your saved status\u2026"),
            error && React.createElement("p", { role: "alert" },
                "Could not load saved status: ",
                error),
            value && React.createElement(React.Fragment, null,
                React.createElement("p", null,
                    "Server configuration: ",
                    React.createElement("strong", null, value.configured ? (value.model_mode === 'mock' ? 'offline model preview enabled' : 'live requests enabled') : 'optional model unavailable')),
                latest && React.createElement("p", null,
                    "Last attempt: ",
                    timeLabel(latest.checked_at),
                    " \u00B7 ",
                    latest.state),
                value.last_success && React.createElement("p", null,
                    value.last_success.model_mode === 'mock' ? 'Last accepted offline preview' : 'Last accepted live response',
                    " \u00B7 ",
                    timeLabel(value.last_success.checked_at)),
                value.last_failure && React.createElement("div", null,
                    React.createElement("h4", null, "Most recent saved error"),
                    React.createElement("p", { className: "muted" },
                        timeLabel(value.last_failure.checked_at),
                        latest?.state === 'success' ? ' · Historical error; a later attempt succeeded.' : ''),
                    React.createElement(LiveIssue, { issue: value.last_failure.issue })),
                !value.last_failure && React.createElement("p", null, "No live errors have been recorded for your account since this feature was installed."),
                (value.attempts?.length ?? 0) > 1 && React.createElement("details", null,
                    React.createElement("summary", null,
                        "Recent attempts (",
                        value.attempts.length,
                        ")"),
                    React.createElement("div", { className: "attempt-list" }, value.attempts.map((a) => React.createElement("details", { key: a.id },
                        React.createElement("summary", null,
                            timeLabel(a.checked_at),
                            " \u00B7 ",
                            a.state),
                        a.issue ? React.createElement(LiveIssue, { issue: a.issue }) : React.createElement("p", null, a.model_mode === 'mock' ? 'Offline preview accepted.' : 'Live answer accepted after evidence checks.')))))),
            React.createElement("button", { type: "button", className: "link", onClick: onRefresh, disabled: loading }, "Refresh saved status (no paid call)"),
            React.createElement("p", { className: "muted" }, "Only your account\u2019s events are shown. Clearing chat history does not erase audit events. Questions, rejected answers, API keys and raw employee data are not saved in this diagnostic history.")));
}
// References are developer-maintained, not arbitrary model output or HTML.
const readingHosts = new Set(['docs.scipy.org', 'www.itl.nist.gov', 'bcallaway11.github.io']);
function checkedURL(value) {
    if (typeof value !== 'string')
        return null;
    try {
        const u = new URL(value);
        return u.protocol === 'https:' && readingHosts.has(u.hostname) && !u.username && !u.password ? u.href : null;
    }
    catch {
        return null;
    }
}
export function LearningSupport({ support, openDocument }) {
    const [error, setError] = React.useState('');
    return React.createElement("details", { className: "learning-support", "data-testid": "learning-support" },
        React.createElement("summary", null, "Terms, calculations & supporting readings"),
        React.createElement("p", null, support.boundary),
        React.createElement("h4", null, "Understand this analysis"),
        support.terms.map((term) => React.createElement("details", { className: "glossary-term", key: term.id },
            React.createElement("summary", null, term.label),
            React.createElement("p", null, term.definition),
            React.createElement("dl", null,
                React.createElement("dt", null, "Unit"),
                React.createElement("dd", null, term.unit),
                React.createElement("dt", null, "Denominator / eligible units"),
                React.createElement("dd", null, term.denominator),
                React.createElement("dt", null, "Calculation"),
                React.createElement("dd", null, term.calculation),
                React.createElement("dt", null, "How to interpret it"),
                React.createElement("dd", null, term.interpretation)),
            React.createElement("p", { className: "muted" },
                "Method references: ",
                term.reference_ids.join(', ')))),
        React.createElement("h4", null, "Approved document references"),
        support.supporting_documents.length ? React.createElement("div", { className: "evidence-pills" }, support.supporting_documents.map((d) => React.createElement("button", { type: "button", key: d.chunk_id, onClick: () => openDocument(d.source_id) },
            d.title,
            " \u00B7 v",
            d.version))) : React.createElement("p", null, "No approved document matched this query. No supporting document was invented."),
        React.createElement("h4", null, "Calculation definitions and further reading"),
        support.references.map((r) => { const url = checkedURL(r.url); return React.createElement("div", { className: "reading-reference", key: r.id },
            React.createElement("strong", null, url ? React.createElement("a", { href: url, target: "_blank", rel: "noopener noreferrer", referrerPolicy: "no-referrer" },
                r.title,
                " \u2197") : r.title),
            React.createElement("p", null,
                r.publisher,
                " \u00B7 ",
                r.kind.replaceAll('_', ' ')),
            r.path && React.createElement("code", null, r.path),
            React.createElement("p", null, r.note)); }),
        React.createElement("p", { className: "muted" },
            "Public links checked ",
            support.references_checked_at,
            ". External pages require internet access and may change. Definitions are bundled for offline use."),
        React.createElement("button", { type: "button", className: "link", onClick: async () => { setError(''); try {
                await download('/agent/learning-guide', 'ActionLoop_Analytics_Reading_Companion.md');
            }
            catch (e) {
                setError(e.message);
            } } }, "Download analytics reading companion (.md)"),
        error && React.createElement("p", { role: "alert" }, error));
}
const retrievalLabels = {
    lexical: 'Lexical retrieval ranks approved sources using keywords (BM25) and hashed term vectors.',
    hybrid: 'Hybrid retrieval combines keyword ranking (BM25) with local semantic embeddings.',
    lexical_fallback: 'Lexical fallback ranks approved sources using keywords (BM25).',
    not_run: 'No guidance search was needed for this answer.',
};
export function ApprovedGuidance({ passages, retrieval, openDocument }) {
    if (!passages.length && (!retrieval || retrieval.status === 'not_requested'))
        return null;
    return React.createElement("section", { className: "approved-guidance", "aria-label": "Retrieved approved guidance" },
        React.createElement("h4", null, "Supporting sources"),
        retrieval?.status === 'conflict' && React.createElement("p", { className: "inline-note amber" },
            React.createElement("strong", null, "Conflicting guidance."),
            " These passages give opposing directions. Check with the policy owner before applying them."),
        passages.length > 0 ? passages.map(p => React.createElement("article", { key: p.chunk_id, className: "guidance-passage" },
            React.createElement("header", null,
                React.createElement("h5", null, p.title),
                React.createElement("small", null,
                    p.section ?? 'Document body',
                    " \u00B7 Version ",
                    p.version)),
            React.createElement("blockquote", null, p.excerpt),
            React.createElement("button", { className: "link", type: "button", onClick: () => openDocument(p.source_id) }, "Open approved document"))) : React.createElement("p", null, "No sufficiently relevant approved guidance was found."),
        retrieval && React.createElement("details", { className: "retrieval-method" },
            React.createElement("summary", null, "How sources were found"),
            React.createElement("p", null, retrievalLabels[retrieval.method]),
            retrieval.fallback_reason && React.createElement("p", null, retrieval.fallback_reason === 'index_mismatch' ? 'The stored vector index needs to be refreshed.' : 'Local embeddings are unavailable.')));
}
//# sourceMappingURL=agent_support.js.map