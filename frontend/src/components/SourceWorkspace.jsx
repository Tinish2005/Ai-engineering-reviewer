import { lazy, Suspense } from 'react';
import { Play, Replace, ChevronDown, ChevronUp, ShieldCheck, GitBranch, FileText, Gauge, ClipboardCheck, Code2, ListChecks } from 'lucide-react';

const MonacoEditor = lazy(() => import('./MonacoEditor'));

const SCOPE = [
  [ShieldCheck, 'Security analysis', 'Potential credentials, unsafe calls and injection risks.'],
  [GitBranch, 'Complexity', 'Cyclomatic, cognitive and per-function metrics.'],
  [FileText, 'Maintainability', 'Structure, parameters, exceptions and documentation.'],
  [Gauge, 'Engineering scoring', 'Rubric 3.0, weighted scores and caps.'],
  [ClipboardCheck, 'Company policies', 'Seven YAML rules and violation details.'],
  [Code2, 'AI-assisted refactoring', 'Gemini recommendations and candidate code.'],
  [ListChecks, 'Static validation', 'Independent reanalysis, interface and security checks.'],
];

export default function SourceWorkspace({ code, onCode, language, onLanguage, languages, busy, backendReady, onSubmit, open, onToggle }) {
  const disabled = !!busy || !code.trim() || !backendReady;
  return (
    <section className="card workspace" aria-label="Code review workspace">
      <section className="workspace-editor" aria-labelledby="editor-title">
        <div className="edh">
          <h2 id="editor-title">Source code</h2>
          <label>Editor syntax
            <select value={language} onChange={e => onLanguage(e.target.value)}>
              {languages.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <button type="button" className="btn dk sm" aria-expanded={open} aria-controls="editor-body" onClick={onToggle}>
            {open ? <ChevronUp className="i" aria-hidden="true" /> : <ChevronDown className="i" aria-hidden="true" />}
            {open ? 'Collapse editor' : 'Expand editor'}
          </button>
          <span className="actions bar">
            <span className="status" role="status">{busy ? 'Processing…' : ''}</span>
            <button type="button" className="btn p" disabled={disabled} onClick={() => onSubmit('review')}>
              {busy === 'review' ? <><span className="spin" aria-hidden="true" />Running review…</> : <><Play className="i" aria-hidden="true" />Run engineering review</>}
            </button>
            <button type="button" className="btn dk" disabled={disabled} onClick={() => onSubmit('refactor')}>
              {busy === 'refactor' ? <><span className="spin" aria-hidden="true" />Generating…</> : <><Replace className="i" aria-hidden="true" />Generate refactor</>}
            </button>
          </span>
        </div>
        <div id="editor-body" className="edwrap" hidden={!open}>
          <Suspense fallback={<div className="ed"><p className="ed-loading">Loading editor…</p></div>}>
            <MonacoEditor value={code} onChange={onCode} language={language} />
          </Suspense>
        </div>
        <div className="disc">
          <span><b>Privacy:</b> AI review may send findings to Gemini; refactoring sends source code to Gemini. Do not submit secrets or confidential code. Code is never executed.</span>
        </div>
      </section>
      <details className="workspace-scope" open>
        <summary><h2>Analysis scope: what gets checked</h2></summary>
        <div className="scope-grid">
          {SCOPE.map(([Icon, title, text]) => (
            <div className="scope-item" key={title}>
              <Icon aria-hidden="true" /><div><strong>{title}</strong><p>{text}</p></div>
            </div>
          ))}
        </div>
        <div className="scope-foot">
          <span><b>Coverage:</b> Python receives AST-based analysis; Java, C and C++ receive limited heuristic analysis. Language is detected by the backend.</span>
          <span>Scores are heuristic and do not prove correctness. Static refactor validation does not establish behavioral equivalence.</span>
          <span>Shared server history is disabled by default; browser history stores metadata only.</span>
        </div>
      </details>
    </section>
  );
}
