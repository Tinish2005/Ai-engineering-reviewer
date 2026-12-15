import { lazy, Suspense, useState } from 'react';
import Banner from './Banner';
import { HISTORY_LIMIT } from '../browserHistory';
import { assessmentLabel } from '../viewModel';

const HistoryChart = lazy(() => import('./HistoryChart'));
const LANGUAGE_LABELS = { python: 'Python', java: 'Java', c: 'C', cpp: 'C++' };
const PAGE = 12;

export default function HistoryPanel({ history, storageError, confirming, onRequestClear, onCancelClear, onConfirmClear }) {
  const [showAll, setShowAll] = useState(false);
  const latest = history.at(-1)?.rubric;
  const mixed = new Set(history.map(r => r.rubric)).size > 1;
  const newestFirst = [...history].reverse();
  const rows = showAll ? newestFirst : newestFirst.slice(0, PAGE);
  return (
    <section className="card" aria-labelledby="history-title">
      <div className="pad bar">
        <h2 id="history-title">Review history</h2>
        <span className="mut small">History is saved in this browser only (up to {HISTORY_LIMIT} analyses; {history.length} saved). No source code or findings are stored. Scores may use different rubric versions.</span>
        <button type="button" className="btn sm sp" disabled={!history.length && !storageError} onClick={onRequestClear}>Clear history</button>
      </div>
      {storageError && <div className="pad" style={{ paddingTop: 0 }}><Banner kind="warn" icon="alert">Browser history storage is unavailable or could not be updated. Current-session history may not survive a reload.</Banner></div>}
      {confirming && (
        <div className="confirm" role="alertdialog" aria-label="Confirm clear history">
          <span>Clear review history from this browser? This cannot be undone.</span>
          <button type="button" className="btn sm" autoFocus onClick={onCancelClear}>Cancel</button>
          <button type="button" className="btn sm danger" onClick={onConfirmClear}>Clear history</button>
        </div>
      )}
      {history.length > 0 ? (
        <>
          <Suspense fallback={<p className="pad mut">Loading history…</p>}><HistoryChart history={history} /></Suspense>
          {mixed && <div className="pad" style={{ paddingTop: 0 }}><Banner kind="neu" icon="info">History includes records from different rubric versions. Scores from different versions may not be directly comparable.</Banner></div>}
          <div className="tw">
            <table>
              <thead><tr><th>Language</th><th>Timestamp</th><th>Type</th><th>Refactor assessment</th><th>Rubric</th><th className="num">Score</th></tr></thead>
              <tbody>
                {rows.map(row => (
                  <tr key={row.id} className={row.rubric === latest ? '' : 'old'}>
                    <td>{LANGUAGE_LABELS[row.language]}</td>
                    <td className="mono small">{new Date(row.at).toLocaleString()}</td>
                    <td>{row.kind === 'refactor' ? 'Refactor' : 'Review'}</td>
                    <td>{row.kind === 'refactor' ? assessmentLabel(row.status) : '—'}</td>
                    <td><span className={`rb ${row.rubric === latest ? 'cur' : 'prev'}`}>{row.rubric}</span></td>
                    <td className="num">{row.originalScore != null ? `${row.originalScore} → ${row.score}` : row.score}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {history.length > PAGE && <div className="pad"><button type="button" className="btn sm" onClick={() => setShowAll(v => !v)}>{showAll ? `Show latest ${PAGE}` : `Show all ${history.length}`}</button></div>}
        </>
      ) : (
        <div className="pad"><div className="empty"><b>No history yet</b><p>Completed analyses are recorded here as metadata only.</p></div></div>
      )}
    </section>
  );
}
