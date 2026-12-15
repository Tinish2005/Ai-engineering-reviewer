export function component(report, type, title) {
  return report?.components?.find(c => c.type === type && (!title || c.title === title));
}
export function historyStats(history) {
  const rows = Array.isArray(history) ? history : [];
  const scores = rows.map(r => r.score).filter(s => typeof s === 'number' && Number.isFinite(s) && s >= 0 && s <= 100);
  return { count: rows.length, best: scores.length ? Math.max(...scores) : null };
}
export function complexityRows(cyclomatic = [], cognitive = []) {
  const rows = new Map();
  for (const [key, entries] of [['cyclomatic', cyclomatic], ['cognitive', cognitive]]) {
    for (const item of entries || []) {
      const id = JSON.stringify([item.name, item.line ?? null]);
      const row = rows.get(id) || { name: item.name, line: item.line ?? null };
      row[key] = item.value; rows.set(id, row);
    }
  }
  return [...rows.values()];
}
export function assessmentLabel(status) {
  return ({no_changes:'No refactoring necessary within analysis scope', static_checks_passed:'Static checks passed', static_checks_failed:'Static checks failed', partial_static_checks:'Partial static assessment'})[status] || 'Validation unavailable';
}
export function requireReport(data, kind) {
  if (data?.type !== kind || (kind === 'review' && !Array.isArray(data.components)) || (kind === 'refactor_assessment' && (!data.validation || typeof data.refactored_code !== 'string' || !data.refactored_code.trim()))) throw new Error(data?.message || 'Unexpected response from backend.');
  return data;
}

// ---- Presentation helpers (pure; no new data is invented, everything derives from backend fields) ----
const isNum = v => typeof v === 'number' && Number.isFinite(v);
export const SEVERITIES = ['critical', 'high', 'medium', 'low'];
export function humanize(value) { return String(value ?? '').replaceAll('_', ' ').trim(); }
export function severityClass(severity) { return SEVERITIES.includes(severity) ? severity : 'unknown'; }
export function percent(value) { return isNum(value) ? Math.min(100, Math.max(0, value)) : null; }

const METRIC_ORDER = ['total_lines', 'code_lines', 'blank_lines', 'comment_lines', 'function_count', 'class_count', 'comment_ratio_pct', 'docstring_coverage_pct'];
const METRIC_ALWAYS = ['total_lines', 'code_lines', 'function_count', 'class_count', 'comment_ratio_pct'];
const METRIC_LABELS = { total_lines: 'Total lines', code_lines: 'Code lines', blank_lines: 'Blank lines', comment_lines: 'Comment lines', function_count: 'Functions', class_count: 'Classes', comment_ratio_pct: 'Comments %', docstring_coverage_pct: 'Documentation coverage %' };
const scalar = v => isNum(v) || typeof v === 'string' || typeof v === 'boolean';
function metricValue(v) { return v === undefined || v === null || v === '' ? '—' : typeof v === 'boolean' ? (v ? 'Yes' : 'No') : v; }
// The five original metrics always appear (— when absent); every other scalar the backend returns is shown too.
export function metricRows(data) {
  const source = data && typeof data === 'object' && !Array.isArray(data) ? data : {};
  const extras = Object.keys(source).filter(k => !METRIC_ORDER.includes(k) && scalar(source[k]));
  const keys = [...METRIC_ORDER.filter(k => METRIC_ALWAYS.includes(k) || scalar(source[k])), ...extras];
  return keys.map(key => {
    const text = humanize(key);
    return { key, label: METRIC_LABELS[key] || text.charAt(0).toUpperCase() + text.slice(1), value: metricValue(source[key]) };
  });
}

export function findingSections(components) {
  const sections = [];
  for (const c of components || []) {
    if (c?.type === 'finding_list') sections.push({ title: c.title || 'Findings', findings: Array.isArray(c.findings) ? c.findings : [], coverage: c.docstring_coverage_pct ?? null });
    else if (c?.type === 'complexity_card') sections.push({ title: c.title || 'Complexity', findings: Array.isArray(c.findings) ? c.findings : [], coverage: null });
  }
  return sections.map((section, index) => ({ ...section, index }));
}
export function severityCounts(sections) {
  const all = sections.flatMap(s => s.findings);
  const counts = { all: all.length };
  for (const sev of SEVERITIES) counts[sev] = all.filter(f => f?.severity === sev).length;
  return counts;
}
// With no filter every analyzer is listed (even when empty); with a filter only matching analyzers remain.
export function filterSections(sections, severity = 'all', category = 'all') {
  const unfiltered = severity === 'all' && category === 'all';
  return sections
    .filter(s => category === 'all' || String(s.index) === String(category))
    .map(s => ({ ...s, findings: severity === 'all' ? s.findings : s.findings.filter(f => f?.severity === severity) }))
    .filter(s => unfiltered || s.findings.length > 0);
}

export function ruleCounts(card) {
  if (!card) return null;
  const results = Array.isArray(card.results) ? card.results : [];
  const n = status => results.filter(r => r?.status === status).length;
  return {
    checked: card.rules_checked ?? results.length,
    passed: isNum(card.rules_passed) ? card.rules_passed : n('pass'),
    failed: isNum(card.rules_failed) ? card.rules_failed : n('fail'),
    notChecked: isNum(card.rules_not_checked) ? card.rules_not_checked : n('not_checked'),
    listed: results.length,
  };
}

export function formatDelta(value) { return isNum(value) ? (value > 0 ? `+${value}` : String(value)) : '—'; }
export function deltaTone(value) { return !isNum(value) || value === 0 ? 'neutral' : value > 0 ? 'positive' : 'negative'; }
export function sameCode(a, b) { return typeof a === 'string' && typeof b === 'string' && a.trim() === b.trim(); }

// Only the four statuses the backend defines; anything else is reported as unavailable, never as success.
export function assessmentBanner(status) {
  const known = {
    static_checks_passed: { kind: 'ok', icon: 'check', text: 'The candidate passed the configured static checks. This does not verify runtime behavior.' },
    static_checks_failed: { kind: 'bad', icon: 'x', text: 'One or more static validation checks failed. The candidate should not be treated as an improvement.' },
    no_changes: { kind: 'neu', icon: 'info', text: 'No changes were proposed within the analysis scope. This is not a failure.' },
    partial_static_checks: { kind: 'warn', icon: 'alert', text: 'Only some static checks could be assessed. Treat this result as incomplete.' },
  }[status];
  return { label: assessmentLabel(status), ...(known || { kind: 'neu', icon: 'info', text: 'The backend did not return a recognised validation status.' }) };
}
export function checkTone(status) { return status === 'pass' ? 'pass' : status === 'fail' ? 'fail' : status === 'warn' || status === 'warning' ? 'warn' : 'info'; }

export function regenerationSummary(regeneration) {
  if (!regeneration || typeof regeneration !== 'object') return null;
  const extras = Object.entries(regeneration).filter(([k, v]) => !['attempted', 'outcome'].includes(k) && scalar(v)).map(([k, v]) => [humanize(k), String(v)]);
  return { attempted: Boolean(regeneration.attempted), outcome: regeneration.outcome ? humanize(regeneration.outcome) : null, extras };
}
