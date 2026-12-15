import { useState } from 'react';
import A2UIRenderer from './A2UIRenderer';
import ExportButtons from './ExportButtons';
import FindingsPanel from './FindingsPanel';
import OverviewPanel from './OverviewPanel';
import ValidationPanel from './ValidationPanel';
import { component, findingSections, ruleCounts } from '../viewModel';

export default function ResultsPanel({ report, review, snapshot, analysis, onAnalysis }) {
  const refactor = report.type === 'refactor_assessment';
  const [tab, setTab] = useState('overview');
  const [view, setView] = useState('split');
  const comps = review?.components || [];
  const scoreCard = component(review, 'score_card');
  const ruleCard = component(review, 'rule_check_card');
  const rules = ruleCounts(ruleCard);
  const findingTotal = findingSections(comps).reduce((n, s) => n + s.findings.length, 0);
  const original = report.original_code ?? snapshot;
  const label = refactor ? 'Refactor assessment' : 'Engineering review';

  const tabs = [
    ['overview', 'Overview'],
    ['findings', 'Findings', findingTotal],
    ['rules', 'Company Rules', rules ? `${rules.passed}/${rules.passed + rules.failed}` : undefined, rules?.failed > 0],
    ['code', 'Code & Validation'],
    ['all', 'All Sections'],
  ];

  const overview = <OverviewPanel report={report} refactor={refactor} review={review} original={original} view={view} onView={setView} onOpenCode={() => setTab('code')} />;
  const findings = <FindingsPanel components={comps} />;
  const rulesView = ruleCard ? <A2UIRenderer components={comps.filter(c => c.type === 'rule_check_card')} /> : <div className="empty"><b>No company rule results were returned for this analysis.</b></div>;
  const code = <ValidationPanel report={report} refactor={refactor} original={original} view={view} onView={setView} />;
  const panels = { overview, findings, rules: rulesView, code };

  function onKeyDown(event) {
    const keys = ['ArrowLeft', 'ArrowRight', 'Home', 'End'];
    if (!keys.includes(event.key)) return;
    event.preventDefault();
    const current = tabs.findIndex(t => t[0] === tab);
    const next = event.key === 'Home' ? 0 : event.key === 'End' ? tabs.length - 1 : (current + (event.key === 'ArrowRight' ? 1 : -1) + tabs.length) % tabs.length;
    setTab(tabs[next][0]);
    document.getElementById(`tab-${tabs[next][0]}`)?.focus();
  }

  return (
    <section aria-label="Analysis results">
      <div className="card">
        <div className="hdr bar">
          <h2>{label}</h2>
          <span className="mut small">{review?.language_label || review?.language || 'Language unavailable'}{scoreCard?.scoring_version ? ` · Rubric ${scoreCard.scoring_version}` : ''}</span>
          {refactor && (
            <div className="seg" role="group" aria-label="Select analysis">
              <button type="button" aria-pressed={analysis === 'original'} onClick={() => onAnalysis('original')}>Original analysis</button>
              <button type="button" aria-pressed={analysis === 'candidate'} onClick={() => onAnalysis('candidate')}>Candidate analysis</button>
            </div>
          )}
          <ExportButtons key={report.type + snapshot} report={report} label={label} />
        </div>
      </div>
      <div className="tabs" role="tablist" aria-label="Report sections" onKeyDown={onKeyDown}>
        {tabs.map(([key, text, count, bad]) => (
          <button key={key} id={`tab-${key}`} type="button" role="tab" aria-selected={tab === key} aria-controls="report-panel" tabIndex={tab === key ? 0 : -1} onClick={() => setTab(key)}>
            {text}{count !== undefined && <span className={`cnt${bad ? ' bad' : ''}`}>{count}</span>}
          </button>
        ))}
      </div>
      <div className="stack" id="report-panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
        {tab === 'all'
          ? [['Overview', overview], ['Findings', findings], ['Company Rules', rulesView], ['Code & Validation', code]].map(([name, body]) => <section key={name} className="stack" style={{ marginTop: 0 }} aria-label={name}><h2>{name}</h2>{body}</section>)
          : panels[tab]}
      </div>
    </section>
  );
}
