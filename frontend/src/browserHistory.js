// Only explicitly allowed, non-source metadata is persisted.
export const HISTORY_KEY = 'engineering-reviewer.history.v1';
export const HISTORY_LIMIT = 100;
const languages = ['python','java','c','cpp'];
const statuses = ['no_changes','static_checks_passed','static_checks_failed','partial_static_checks'];
const score = v => typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 100;
const rubric = v => typeof v === 'string' && /^\d{1,3}\.\d{1,3}$/.test(v) ? v : 'unknown';
function sanitize(row) {
  if (!row || !score(row.score) || !languages.includes(row.language) || !['review','refactor'].includes(row.kind) || !Number.isSafeInteger(row.id) || row.id < 1 || typeof row.at !== 'string' || !Number.isFinite(Date.parse(row.at))) return null;
  const clean = {id:row.id, at:new Date(row.at).toISOString(), kind:row.kind, language:row.language, score:row.score, rubric:rubric(row.rubric)};
  if (row.kind === 'refactor' && score(row.originalScore)) clean.originalScore = row.originalScore;
  if (row.kind === 'refactor' && statuses.includes(row.status)) clean.status = row.status;
  return clean;
}
export function normalizeHistory(rows) {
  if (!Array.isArray(rows)) return [];
  const byId = new Map();
  for (const row of rows) { const clean = sanitize(row); if (clean) byId.set(clean.id, clean); }
  return [...byId.values()].sort((a,b)=>a.id-b.id).slice(-HISTORY_LIMIT);
}
export function readHistory(storage) {
  try { return {rows:normalizeHistory(JSON.parse(storage.getItem(HISTORY_KEY) || '[]')), error:false}; }
  catch { return {rows:[], error:true}; }
}
export function writeHistory(storage, rows) {
  try { storage.setItem(HISTORY_KEY, JSON.stringify(normalizeHistory(rows))); return true; } catch { return false; }
}
export function clearHistory(storage) {
  try { storage.removeItem(HISTORY_KEY); return true; } catch { return false; }
}
export function appendReport(rows, report, now = new Date()) {
  const existing = normalizeHistory(rows);
  const refactor = report?.type === 'refactor_assessment';
  if (!refactor && report?.type !== 'review') return existing;
  const review = refactor ? report.refactored_review : report;
  const card = review?.components?.find(c=>c.type === 'score_card');
  const original = report?.original_review?.components?.find(c=>c.type === 'score_card');
  const value = card?.overall;
  const language = String(review?.language || '').toLowerCase();
  if (!score(value) || !languages.includes(language)) return existing;
  const id = Math.max(now.getTime(), (existing.at(-1)?.id || 0) + 1);
  return normalizeHistory([...existing, {id, at:now.toISOString(), kind:refactor?'refactor':'review', language, score:value, rubric:card.scoring_version, originalScore:original?.overall, status:report.validation?.status}]);
}
export function browserStorage() { try { return globalThis.localStorage; } catch { return undefined; } }
