export const palette = ['#0c9c95', '#6562d9', '#e5aa2c', '#3178bb', '#cb6671', '#77a64b', '#9c68af', '#49778e'];
export function fmt(value, digits = 1) { return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits }) : '—'; }
export function DataTable({ rows, columns = Object.keys(rows[0] ?? {}).map(key => ({ key, label: key.replaceAll('_', ' ') })) }) {
    return React.createElement("details", { className: "data-table" },
        React.createElement("summary", null, "View accessible data table"),
        React.createElement("div", { className: "table-scroll" },
            React.createElement("table", null,
                React.createElement("thead", null,
                    React.createElement("tr", null, columns.map(c => React.createElement("th", { key: c.key }, c.label)))),
                React.createElement("tbody", null, rows.map((r, i) => React.createElement("tr", { key: i }, columns.map(c => React.createElement("td", { key: c.key }, typeof r[c.key] === 'number' ? fmt(r[c.key], 2) : typeof r[c.key] === 'object' && r[c.key] !== null ? JSON.stringify(r[c.key]) : String(r[c.key] ?? '—')))))))));
}
export function LineChart({ data, series, x = 'period', title, onPoint, sharedScale = false }) {
    const W = 680, H = 230, L = 48, R = series.length > 1 && !sharedScale ? 55 : 20, T = 18, B = 34;
    const ids = React.useId().replace(/:/g, '');
    if (!data.length)
        return React.createElement("div", { className: "empty-chart" }, "No released observations for this view.");
    const ranges = series.map(s => { const v = data.map(r => r[s.key]).filter(v => typeof v === 'number'); let lo = Math.min(...v), hi = Math.max(...v); if (!v.length) {
        lo = 0;
        hi = 1;
    } const pad = Math.max(1, (hi - lo) * .18); return { lo: Math.max(0, lo - pad), hi: hi + pad }; });
    if (sharedScale) {
        const lo = Math.min(...ranges.map(r => r.lo)), hi = Math.max(...ranges.map(r => r.hi));
        ranges.forEach(r => { r.lo = lo; r.hi = hi; });
    }
    const px = (i) => L + i * (W - L - R) / Math.max(1, data.length - 1);
    const py = (v, j) => T + (H - T - B) * (1 - (v - ranges[j].lo) / (ranges[j].hi - ranges[j].lo));
    return React.createElement(React.Fragment, null,
        React.createElement("svg", { className: "line-chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": title },
            React.createElement("title", null,
                title,
                "; all displayed periods are observed synthetic data, not forecasts."),
            [0, .25, .5, .75, 1].map((p, i) => React.createElement("g", { key: i },
                React.createElement("line", { x1: L, x2: W - R, y1: T + p * (H - T - B), y2: T + p * (H - T - B), className: "grid-line" }),
                React.createElement("text", { x: L - 8, y: T + p * (H - T - B) + 4, textAnchor: "end" }, fmt(ranges[0].hi - p * (ranges[0].hi - ranges[0].lo), 0)),
                series.length > 1 && !sharedScale && React.createElement("text", { x: W - R + 8, y: T + p * (H - T - B) + 4 }, fmt(ranges[1].hi - p * (ranges[1].hi - ranges[1].lo), 0)))),
            series.map((s, j) => { let path = ''; let open = false; data.forEach((r, i) => { if (typeof r[s.key] !== 'number') {
                open = false;
                return;
            } path += `${open ? 'L' : 'M'}${px(i)},${py(r[s.key], j)} `; open = true; }); return React.createElement("g", { key: s.key },
                React.createElement("path", { d: path, fill: "none", stroke: palette[j % palette.length], strokeWidth: "2.7" }),
                data.map((r, i) => typeof r[s.key] === 'number' ? React.createElement("circle", { key: i, cx: px(i), cy: py(r[s.key], j), r: onPoint ? 4.2 : 3, fill: palette[j % palette.length], tabIndex: onPoint ? 0 : undefined, role: onPoint ? 'button' : undefined, onClick: () => onPoint?.(r), onKeyDown: (e) => { if (e.key === 'Enter')
                        onPoint?.(r); } },
                    React.createElement("title", null,
                        r[x],
                        " \u00B7 ",
                        s.label,
                        ": ",
                        fmt(r[s.key], 2),
                        " ",
                        s.unit ?? '')) : null)); }),
            data.map((r, i) => i === 0 || i === data.length - 1 || i % Math.max(1, Math.ceil(data.length / 6)) === 0 ? React.createElement("text", { key: i, x: px(i), y: H - 9, textAnchor: "middle" }, r[x]) : null)),
        React.createElement("div", { className: "chart-legend" }, series.map((s, j) => React.createElement("span", { key: s.key },
            React.createElement("i", { style: { background: palette[j % palette.length] } }),
            s.label,
            " ",
            s.unit ? `(${s.unit})` : '',
            series.length > 1 ? sharedScale ? ' · shared axis' : j === 0 ? ' · left axis' : ' · right axis' : ''))),
        React.createElement(DataTable, { rows: data, columns: [{ key: x, label: 'Period' }, ...series.map(s => ({ key: s.key, label: s.label }))] }));
}
export function Bars({ data, label = 'name', value = 'score', title, max, unit = '' }) {
    const bound = max ?? Math.max(1, ...data.map(r => Math.abs(Number(r[value]) || 0)));
    return React.createElement("div", { className: "bars", role: "img", "aria-label": title },
        data.length ? data.map((r, i) => React.createElement("div", { className: "bar-row", key: String(r[label]) + i },
            React.createElement("span", { className: "bar-label", title: r[label] }, r[label]),
            React.createElement("div", { className: "bar-track" },
                React.createElement("div", { className: "bar-fill", style: { width: `${Math.min(100, Math.abs(Number(r[value]) || 0) / bound * 100)}%`, background: palette[i % palette.length] } })),
            React.createElement("strong", null,
                fmt(r[value], 1),
                unit))) : React.createElement("p", { className: "muted" }, "No released cells."),
        React.createElement(DataTable, { rows: data, columns: [{ key: label, label: 'Category' }, { key: value, label: title }] }));
}
export function Scatter({ data, x = 'engagement', y = 'absence_rate', title, xLabel = 'Engagement index', yLabel = 'Absenteeism (%)', onSelect }) {
    const rows = data.filter(r => typeof r[x] === 'number' && typeof r[y] === 'number');
    const W = 640, H = 260, L = 60, R = 30, T = 20, B = 48;
    if (!rows.length)
        return React.createElement("div", { className: "empty-chart" }, "No complete released pairs.");
    let xmin = Math.min(0, ...rows.map(r => r[x])), xmax = Math.max(1, ...rows.map(r => r[x]));
    let ymin = Math.min(0, ...rows.map(r => r[y])), ymax = Math.max(1, ...rows.map(r => r[y]));
    if (x === 'engagement') {
        xmin = Math.max(0, Math.min(...rows.map(r => r[x])) - 5);
        xmax = Math.min(100, xmax + 5);
    }
    else {
        xmin -= 1;
        xmax += 1;
    }
    ymin -= .2;
    ymax += .2;
    const px = (v) => L + (v - xmin) / (xmax - xmin) * (W - L - R);
    const py = (v) => H - B - (v - ymin) / (ymax - ymin) * (H - T - B);
    return React.createElement(React.Fragment, null,
        React.createElement("svg", { className: "scatter-chart", viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": title },
            React.createElement("title", null,
                title,
                ". Select a team to inspect its authorized context."),
            [0, .25, .5, .75, 1].map((v, i) => React.createElement("g", { key: i },
                React.createElement("line", { className: "grid-line", x1: L, x2: W - R, y1: T + v * (H - T - B), y2: T + v * (H - T - B) }),
                React.createElement("text", { x: L - 8, y: T + v * (H - T - B) + 4, textAnchor: "end" }, fmt(ymax - v * (ymax - ymin), 1)),
                React.createElement("text", { x: L + v * (W - L - R), y: H - B + 20, textAnchor: "middle" }, fmt(xmin + v * (xmax - xmin), 0)))),
            xmin < 0 && xmax > 0 && React.createElement("line", { x1: px(0), x2: px(0), y1: T, y2: H - B, stroke: "#91a5b7", strokeDasharray: "4 4" }),
            ymin < 0 && ymax > 0 && React.createElement("line", { x1: L, x2: W - R, y1: py(0), y2: py(0), stroke: "#91a5b7", strokeDasharray: "4 4" }),
            rows.map((r, i) => React.createElement("circle", { key: r.team_id ?? i, cx: px(r[x]), cy: py(r[y]), r: 6, fill: (r.score ?? 0) >= 35 ? '#df9c23' : '#159e99', opacity: ".75", tabIndex: onSelect ? 0 : undefined, role: onSelect ? 'button' : undefined, onClick: () => onSelect?.(r), onKeyDown: (e) => { if (e.key === 'Enter')
                    onSelect?.(r); } },
                React.createElement("title", null,
                    r.team ?? r.team_id,
                    ": ",
                    xLabel,
                    " ",
                    fmt(r[x], 2),
                    "; ",
                    yLabel,
                    " ",
                    fmt(r[y], 2)))),
            React.createElement("text", { x: (W + L - R) / 2, y: H - 4, textAnchor: "middle" }, xLabel),
            React.createElement("text", { transform: `translate(13 ${(H - B) / 2}) rotate(-90)`, textAnchor: "middle" }, yLabel)),
        React.createElement(DataTable, { rows: rows, columns: [{ key: 'team', label: 'Team' }, { key: x, label: xLabel }, { key: y, label: yLabel }] }));
}
export function Histogram({ data, title }) {
    const max = Math.max(1, ...data.map(r => r.count));
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "histogram", role: "img", "aria-label": title }, data.map((r, i) => React.createElement("div", { className: "hist-bin", key: i },
            React.createElement("div", { style: { height: `${Math.max(1, r.count / max * 100)}%` }, title: `${r.low}–${r.high}: ${r.count} teams` },
                React.createElement("span", null, r.count))))),
        React.createElement("div", { className: "hist-labels" },
            React.createElement("span", null, fmt(data[0]?.low, 1)),
            React.createElement("span", null, "Released teams"),
            React.createElement("span", null, fmt(data[data.length - 1]?.high, 1))),
        React.createElement(DataTable, { rows: data, columns: [{ key: 'low', label: 'Lower bound' }, { key: 'high', label: 'Upper bound' }, { key: 'count', label: 'Teams' }] }));
}
export function Heatmap({ rows, dimensions, onSelect }) {
    return React.createElement("div", { className: "heatmap-scroll" },
        React.createElement("table", { className: "heatmap" },
            React.createElement("thead", null,
                React.createElement("tr", null,
                    React.createElement("th", null, "Team / dimension"),
                    dimensions.map(d => React.createElement("th", { key: d, title: d }, d.replace(' and ', ' & '))))),
            React.createElement("tbody", null, rows.map(r => React.createElement("tr", { key: r.team_id },
                React.createElement("th", null,
                    React.createElement("button", { className: "link", onClick: () => onSelect(r.team_id) }, r.team)),
                dimensions.map(d => { const v = r.scores[d]; return React.createElement("td", { key: d, style: { background: typeof v === 'number' ? `hsl(${v >= 65 ? 178 : 38} 53% ${96 - Math.min(100, v) * .3}%)` : '#eef1f5' }, title: `${d}: ${fmt(v)}` }, fmt(v, 0)); }))))));
}
//# sourceMappingURL=charts.js.map