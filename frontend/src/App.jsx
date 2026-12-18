import { useState, useEffect, useRef } from 'react';
import { TriangleAlert } from 'lucide-react';
import Header from './components/Header';
import DashboardStats from './components/DashboardStats';
import SourceWorkspace from './components/SourceWorkspace';
import ResultsPanel from './components/ResultsPanel';
import HistoryPanel from './components/HistoryPanel';
import Banner from './components/Banner';
import BackendStatus from './components/BackendStatus';
import { useBackendReadiness } from './api/useBackendReadiness';
import { runReview, generateRefactor } from './api/reviewApi';
import { component, historyStats, requireReport } from './viewModel';
import { appendReport, browserStorage, readHistory, writeHistory, clearHistory, HISTORY_KEY } from './browserHistory';
import './index.css';

const LANGUAGES = [['python', 'Python'], ['java', 'Java'], ['c', 'C'], ['cpp', 'C++']];

export default function App() {
  const [code, setCode] = useState('def hello():\n    print("Hello World")\n');
  const [language, setLanguage] = useState('python');
  const [report, setReport] = useState(null);
  const [snapshot, setSnapshot] = useState('');
  const [historyState, setHistoryState] = useState(() => readHistory(browserStorage()));
  const {rows: history, error: historyError} = historyState;
  const historyRef = useRef(history);
  const storageFailed = useRef(historyError);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [retryKind, setRetryKind] = useState('');
  const [analysis, setAnalysis] = useState('candidate');
  const [runId, setRunId] = useState(0);
  const [editorOpen, setEditorOpen] = useState(true);
  const [confirming, setConfirming] = useState(false);
  const lock = useRef(false);
  const backend = useBackendReadiness();
  useEffect(() => {
    function sync(event) {
      if (event.key !== HISTORY_KEY && event.key !== null) return;
      const next = readHistory(browserStorage());
      historyRef.current = next.rows; storageFailed.current = next.error; setHistoryState(next);
    }
    window.addEventListener('storage', sync);
    return () => window.removeEventListener('storage', sync);
  }, []);
  function recordHistory(data) {
    const storage = browserStorage();
    const latest = readHistory(storage);
    const base = latest.error || storageFailed.current ? historyRef.current : latest.rows;
    const rows = appendReport(base, data);
    const saved = writeHistory(storage, rows);
    historyRef.current = rows; storageFailed.current = !saved;
    setHistoryState({rows, error:!saved});
  }
  function removeHistory() {
    const cleared = clearHistory(browserStorage());
    if (cleared) historyRef.current = [];
    storageFailed.current = !cleared;
    setHistoryState({rows:historyRef.current, error:!cleared});
    setConfirming(false);
  }
  async function submit(kind) {
    if (lock.current || !code.trim() || !backend.ready) return;
    lock.current = true; setBusy(kind); setError(''); setRetryKind(''); setReport(null);
    const source = code;
    try {
      const data = kind === 'review' ? await runReview(source) : await generateRefactor(source);
      const validated = requireReport(data, kind === 'review' ? 'review' : 'refactor_assessment');
      setReport(validated);
      setSnapshot(source); setAnalysis('candidate'); setRunId(n => n + 1);
      recordHistory(validated);
    } catch (err) {
      setError(err?.response?.data?.message || err?.message || 'Request failed.');
      setRetryKind(kind);
      if (err?.code === 'ERR_NETWORK' || err?.code === 'ECONNABORTED' || err?.code === 'ETIMEDOUT' || [502, 503, 504].includes(err?.response?.status)) backend.recheck();
    }
    finally { lock.current = false; setBusy(''); }
  }
  const stats = historyStats(history);
  const refactor = report?.type === 'refactor_assessment';
  const review = refactor ? (analysis === 'original' ? report.original_review : report.refactored_review) : report;
  const rules = component(review, 'rule_check_card');
  const retryDisabled = !!busy || !code.trim() || !backend.ready;
  return <>
    <Header />
    <main>
      <DashboardStats items={[['Recent analyses', stats.count], ['Best recent score', stats.best ?? '—'], ['Supported languages', LANGUAGES.length], ['Rules checked', rules?.rules_checked ?? '—']]} />
      <BackendStatus status={backend.status} onRecheck={backend.recheck} />
      <SourceWorkspace backendReady={backend.ready} code={code} onCode={setCode} language={language} onLanguage={setLanguage} languages={LANGUAGES} busy={busy} onSubmit={submit} open={editorOpen} onToggle={() => setEditorOpen(o => !o)} />
      {busy && <section className="card pad" aria-busy="true"><p className="k" role="status">{busy === 'review' ? 'Running engineering review…' : 'Generating and assessing refactor…'}</p><div className="skel" style={{width:'55%'}} /><div className="skel" /><div className="skel" style={{width:'80%'}} /><p className="mut small">Buttons are disabled to prevent duplicate submissions.</p></section>}
      {error && <div className="bn b-bad" role="alert"><TriangleAlert className="i" aria-hidden="true" /><div><b>{error}</b> Your code is still in the editor and nothing was saved to history. {retryKind && <button type="button" className="btn sm" disabled={retryDisabled} onClick={() => submit(retryKind)}>Try again</button>}</div></div>}
      {!report && !busy && !error && <div className="empty"><b>No review yet</b><p>Paste or edit code above, then choose <b>Run engineering review</b> or <b>Generate refactor</b>. Results appear here.</p></div>}
      {report && snapshot !== code && <Banner kind="warn" icon="alert">Editor changed since submission. Results and downloads refer to the submitted snapshot.</Banner>}
      {report && component(review, 'ai_summary')?.reason === 'quota_exhausted' && <div className="bn b-warn" role="status"><TriangleAlert className="i" aria-hidden="true" /><div>Gemini quota or rate limit reached. Static results are available. Retry when your quota resets. <button type="button" className="btn sm" disabled={retryDisabled} onClick={() => submit(refactor ? 'refactor' : 'review')}>Try again</button></div></div>}
      {report && <ResultsPanel key={runId} report={report} review={review} snapshot={snapshot} analysis={analysis} onAnalysis={setAnalysis} />}
      <HistoryPanel history={history} storageError={historyError} confirming={confirming} onRequestClear={() => setConfirming(true)} onCancelClear={() => setConfirming(false)} onConfirmClear={removeHistory} />
    </main>
  </>;
}
