export const palette = ['#0c9c95', '#6562d9', '#e5aa2c', '#3178bb', '#cb6671', '#77a64b', '#9c68af', '#49778e'];
export function fmt(value, digits = 1) { return typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits }) : '—'; }
export function fieldLabel(key) { return typeof key === 'string' && key ? key.replaceAll('_', ' ').replace(/^./, letter => letter.toUpperCase()) : 'Unavailable'; }
export function ReadableValue({ value }) {
    if (value == null)
        return React.createElement("span", null, "\u2014");
    if (Array.isArray(value))
        return value.length ? React.createElement("ul", { className: "field-list" }, value.map((item, i) => React.createElement("li", { key: i },
            React.createElement(ReadableValue, { value: item })))) : React.createElement("span", null, "None");
    if (typeof value === 'object') {
        const entries = Object.entries(value);
        return entries.length ? React.createElement("dl", { className: "field-list" }, entries.map(([key, item]) => React.createElement("div", { key: key },
            React.createElement("dt", null, fieldLabel(key)),
            React.createElement("dd", null,
                React.createElement(ReadableValue, { value: item }))))) : React.createElement("span", null, "No details");
    }
    return React.createElement("span", null, typeof value === 'boolean' ? (value ? 'Yes' : 'No') : typeof value === 'number' ? value.toLocaleString(undefined, { maximumFractionDigits: 4 }) : String(value));
}
export function DataTable({ rows, columns = Object.keys(rows[0] ?? {}).map(key => ({ key, label: fieldLabel(key) })), summary = 'View accessible data table', expanded }) {
    return React.createElement("details", { className: "data-table", open: expanded },
        React.createElement("summary", null, summary),
        React.createElement("div", { className: "table-scroll" },
            React.createElement("table", null,
                React.createElement("thead", null,
                    React.createElement("tr", null, columns.map(c => React.createElement("th", { scope: "col", key: c.key }, c.label)))),
                React.createElement("tbody", null, rows.map((r, i) => React.createElement("tr", { key: i }, columns.map(c => React.createElement("td", { key: c.key },
                    React.createElement(ReadableValue, { value: r[c.key] })))))))));
}
export function LineChart({ data, series, x = 'period', title, scope, onPoint, sharedScale = false }) {
    const W = 680, H = 250, L = 48, R = series.length > 1 && !sharedScale ? 55 : 35, T = 18, B = 51;
    const caption = React.useId();
    if (!data.length)
        return React.createElement("div", { className: "empty-chart" }, "No released observations for this view.");
    const ranges = series.map(s => { const v = data.map(r => r[s.key]).filter(v => typeof v === 'number' && Number.isFinite(v)); let lo = Math.min(...v), hi = Math.max(...v); if (!v.length) {
        lo = 0;
        hi = 1;
    } const pad = Math.max(1, (hi - lo) * .18); return { lo: lo < 0 ? lo - pad : Math.max(0, lo - pad), hi: hi + pad }; });
    if (sharedScale) {
        const lo = Math.min(...ranges.map(r => r.lo)), hi = Math.max(...ranges.map(r => r.hi));
        ranges.forEach(r => { r.lo = lo; r.hi = hi; });
    }
    const px = (i) => L + i * (W - L - R) / Math.max(1, data.length - 1);
    const py = (v, j) => T + (H - T - B) * (1 - (v - ranges[j].lo) / (ranges[j].hi - ranges[j].lo));
    const axis = x === 'period' ? 'Reporting quarter' : fieldLabel(x);
    const first = data[0][x], last = data[data.length - 1][x];
    return React.createElement("figure", { className: "labeled-chart" },
        React.createElement("figcaption", { id: caption },
            React.createElement("strong", null, title),
            scope && React.createElement("span", null,
                scope,
                " \u00B7 ",
                first === last ? first : `${first} to ${last}`)),
        React.createElement("svg", { className: "line-chart", viewBox: `0 0 ${W} ${H}`, role: onPoint ? 'group' : 'img', "aria-labelledby": caption },
            [0, .25, .5, .75, 1].map((p, i) => React.createElement("g", { key: i },
                React.createElement("line", { x1: L, x2: W - R, y1: T + p * (H - T - B), y2: T + p * (H - T - B), className: "grid-line" }),
                React.createElement("text", { x: L - 8, y: T + p * (H - T - B) + 4, textAnchor: "end" }, fmt(ranges[0].hi - p * (ranges[0].hi - ranges[0].lo), 0)),
                series.length > 1 && !sharedScale && React.createElement("text", { x: W - R + 8, y: T + p * (H - T - B) + 4 }, fmt(ranges[1].hi - p * (ranges[1].hi - ranges[1].lo), 0)))),
            series.map((s, j) => { let path = ''; let open = false; data.forEach((r, i) => { if (typeof r[s.key] !== 'number') {
                open = false;
                return;
            } path += `${open ? 'L' : 'M'}${px(i)},${py(r[s.key], j)} `; open = true; }); return React.createElement("g", { key: s.key },
                React.createElement("path", { d: path, fill: "none", stroke: palette[j % palette.length], strokeWidth: "2.7" }),
                data.map((r, i) => typeof r[s.key] === 'number' ? React.createElement("circle", { key: i, cx: px(i), cy: py(r[s.key], j), r: onPoint ? 4.2 : 3, fill: palette[j % palette.length], tabIndex: onPoint ? 0 : undefined, role: onPoint ? 'button' : undefined, onClick: () => onPoint?.(r), onKeyDown: (e) => { if (onPoint && (e.key === 'Enter' || e.key === ' ')) {
                        e.preventDefault();
                        onPoint(r);
                    } } },
                    React.createElement("title", null,
                        r[x],
                        " \u00B7 ",
                        s.label,
                        ": ",
                        fmt(r[s.key], 2),
                        " ",
                        s.unit ?? '')) : null)); }),
            data.map((r, i) => { const stride = Math.max(1, Math.ceil(data.length / 6)); return i === 0 || i === data.length - 1 || (i % stride === 0 && data.length - 1 - i >= stride) ? React.createElement("text", { key: i, x: px(i), y: H - 30, textAnchor: "middle" }, r[x]) : null; }),
            React.createElement("text", { x: (W + L - R) / 2, y: H - 6, textAnchor: "middle" }, axis)),
        React.createElement("div", { className: "chart-legend" }, series.map((s, j) => React.createElement("span", { key: s.key },
            React.createElement("i", { style: { background: palette[j % palette.length] } }),
            s.label,
            " ",
            s.unit ? `(${s.unit})` : '',
            series.length > 1 ? sharedScale ? ' · same scale' : j === 0 ? ' · left axis' : ' · right axis' : ''))),
        React.createElement(DataTable, { rows: data, columns: [{ key: x, label: axis }, ...series.map(s => ({ key: s.key, label: s.unit ? `${s.label} (${s.unit})` : s.label }))] }));
}
export function Bars({ data, label = 'name', value = 'score', title, max, unit = '', signed = false, showTable = true }) {
    const bound = max ?? Math.max(1, ...data.map(r => Math.abs(Number(r[value]) || 0)));
    return React.createElement(React.Fragment, null,
        React.createElement("div", { className: "bars", role: "img", "aria-label": title },
            data.length ? data.map((r, i) => {
                const number = Number(r[value]) || 0;
                const width = Math.min(100, Math.abs(number) / bound * 100) * (signed ? 0.5 : 1);
                return React.createElement("div", { className: "bar-row", key: String(r[label]) + i },
                    React.createElement("span", { className: "bar-label", title: r[label] }, r[label]),
                    React.createElement("div", { className: `bar-track${signed ? ' signed-track' : ''}` },
                        React.createElement("div", { className: "bar-fill", style: {
                                width: `${width}%`, background: signed ? '#0b756d' : palette[i % palette.length],
                                insetInlineStart: signed ? `${number < 0 ? 50 - width : 50}%` : undefined,
                            } })),
                    React.createElement("strong", null,
                        fmt(r[value], signed ? 2 : 1),
                        unit));
            }) : React.createElement("p", { className: "muted" }, "No released cells."),
            signed && data.length > 0 && React.createElement("div", { className: "bar-row signed-axis", "aria-hidden": "true" },
                React.createElement("span", null),
                React.createElement("div", null,
                    React.createElement("span", null,
                        "\u2212",
                        bound),
                    React.createElement("span", null, "0"),
                    React.createElement("span", null,
                        "+",
                        bound)))),
        showTable && data.length > 0 && React.createElement(DataTable, { rows: data, columns: [{ key: label, label: 'Category' }, { key: value, label: title }] }));
}
export function Scatter({ data, x = 'engagement', y = 'absence_rate', title, context, xLabel = 'Engagement index (points out of 100)', yLabel = 'Absenteeism (%)', onSelect }) {
    const rows = data.filter(r => typeof r[x] === 'number' && typeof r[y] === 'number');
    const W = 640, H = 260, L = 60, R = 30, T = 20, B = 48;
    const caption = React.useId();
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
    return React.createElement("figure", { className: "labeled-chart" },
        React.createElement("figcaption", { id: caption },
            React.createElement("strong", null, title),
            context && React.createElement("span", null, context)),
        React.createElement("svg", { className: "scatter-chart", viewBox: `0 0 ${W} ${H}`, role: onSelect ? 'group' : 'img', "aria-labelledby": caption },
            [0, .25, .5, .75, 1].map((v, i) => React.createElement("g", { key: i },
                React.createElement("line", { className: "grid-line", x1: L, x2: W - R, y1: T + v * (H - T - B), y2: T + v * (H - T - B) }),
                React.createElement("text", { x: L - 8, y: T + v * (H - T - B) + 4, textAnchor: "end" }, fmt(ymax - v * (ymax - ymin), 1)),
                React.createElement("text", { x: L + v * (W - L - R), y: H - B + 20, textAnchor: "middle" }, fmt(xmin + v * (xmax - xmin), 0)))),
            xmin < 0 && xmax > 0 && React.createElement("line", { x1: px(0), x2: px(0), y1: T, y2: H - B, stroke: "#91a5b7", strokeDasharray: "4 4" }),
            ymin < 0 && ymax > 0 && React.createElement("line", { x1: L, x2: W - R, y1: py(0), y2: py(0), stroke: "#91a5b7", strokeDasharray: "4 4" }),
            rows.map((r, i) => React.createElement("circle", { key: r.team_id ?? i, cx: px(r[x]), cy: py(r[y]), r: 6, fill: (r.score ?? 0) >= 35 ? '#df9c23' : '#159e99', opacity: ".75", tabIndex: onSelect ? 0 : undefined, role: onSelect ? 'button' : undefined, onClick: () => onSelect?.(r), onKeyDown: (e) => { if (onSelect && (e.key === 'Enter' || e.key === ' ')) {
                    e.preventDefault();
                    onSelect(r);
                } } },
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
const rangeNumber = new Intl.NumberFormat(undefined, { maximumFractionDigits: 4 });
export function Histogram({ data, title, unit }) {
    if (!data.length)
        return React.createElement("p", { className: "empty-chart" }, "No released team values are available for this metric.");
    const count = data.reduce((sum, range) => sum + range.count, 0);
    const max = Math.max(...data.map(range => range.count));
    const suffix = unit === '%' ? '%' : unit === 'count' ? '' : unit === 'index' ? ' index points' : ` ${unit}`;
    const value = (number) => rangeNumber.format(number) + suffix;
    const ranges = data.map(({ low, high, count }, i) => ({ count, label: low === high ? value(low) : `${value(low)} to ${unit === 'count' || i === data.length - 1 ? '' : 'under '}${value(high)}` }));
    const mostCommon = ranges.filter(range => range.count === max);
    const mostCommonLabel = mostCommon.length === 1 ? mostCommon[0].label : null;
    const identical = data.length === 1 && data[0].low === data[0].high;
    return React.createElement("div", { className: "distribution-chart" },
        React.createElement("div", { className: "distribution-highlight" },
            React.createElement("div", null,
                React.createElement("strong", null, rangeNumber.format(count)),
                ' ',
                React.createElement("span", null, count === 1 ? 'team included' : 'teams included')),
            React.createElement("div", null,
                React.createElement("strong", null, mostCommonLabel ?? `${rangeNumber.format(max)} ${max === 1 ? 'team' : 'teams'}`),
                ' ',
                React.createElement("span", null, mostCommonLabel ? (identical ? 'Recorded value' : 'Most common range') : 'Highest count across tied ranges'))),
        React.createElement("table", { className: "distribution-table" },
            React.createElement("caption", { className: "sr-only" },
                title,
                " by team in the selected quarter"),
            React.createElement("thead", null,
                React.createElement("tr", null,
                    React.createElement("th", { scope: "col" }, unit === 'count' ? 'Incidents per team' : 'Team value'),
                    React.createElement("th", { scope: "col" }, "Number of teams"))),
            React.createElement("tbody", null, ranges.map(range => React.createElement("tr", { key: range.label, "data-peak": range.count === max },
                React.createElement("th", { scope: "row" }, range.label),
                React.createElement("td", null,
                    React.createElement("div", { className: "distribution-count" },
                        React.createElement("span", { className: "distribution-track", "aria-hidden": "true" },
                            React.createElement("span", { style: { width: `${range.count / count * 100}%` } })),
                        React.createElement("strong", null, rangeNumber.format(range.count)))))))));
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