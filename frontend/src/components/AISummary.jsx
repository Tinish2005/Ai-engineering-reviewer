import { TriangleAlert } from 'lucide-react';
import { humanize, severityClass } from '../viewModel';

export default function AISummary({ title, summary, status, model, reason, priority_issues = [], suggestions = [] }) {
  const fallback = status === 'deterministic_fallback';
  const generated = status === 'ai_generated';
  return (
    <section className="card pad">
      <div className="bar" style={{ marginBottom: 8 }}>
        <p className="k" style={{ margin: 0 }}>{title || 'AI reasoning'}</p>
        <span className={`chip${generated ? ' ai' : ''}`}>{fallback && <TriangleAlert className="i" aria-hidden="true" />}{generated ? 'AI generated' : fallback ? 'Deterministic fallback' : 'Status unavailable'}</span>
        {(model || fallback) && <span className="mut mono small sp">Model: {model || 'not used'}</span>}
      </div>
      {fallback && (
        <div className="bn b-warn" role="status" style={{ marginBottom: 10 }}>
          <TriangleAlert className="i" aria-hidden="true" />
          <div><b>AI unavailable. Static findings are still available.</b>{reason && <> Fallback reason: {humanize(reason)}.</>}</div>
        </div>
      )}
      {summary && <p style={{ marginBottom: 12 }}>{summary}</p>}
      <p className="k">Priority findings</p>
      {priority_issues.length
        ? priority_issues.map((issue, i) => (
          <article key={i} className="ai-item">
            <div className="t"><span className={`tag s-${severityClass(issue.severity)}`}>{issue.severity || 'unknown'}</span><strong>{issue.title}</strong></div>
            {issue.reason && <p>{issue.reason}</p>}
            {issue.impact && <p className="mut">{issue.impact}</p>}
          </article>
        ))
        : <p className="mut small">No priority issues listed.</p>}
      <p className="k" style={{ marginTop: 12 }}>Recommendations</p>
      {suggestions.length
        ? suggestions.map((s, i) => (
          <article className="ai-item" key={i}>
            {typeof s === 'string' ? <p>{s}</p> : <><strong>{s.area}</strong><p>{s.recommendation || s.text}</p>{s.related_issue && <p className="mut small">Related issue: {s.related_issue}</p>}</>}
          </article>
        ))
        : <p className="mut small">No recommendations returned.</p>}
      <p className="mut small" style={{ marginTop: 12 }}>This explanation does not determine the score. The engineering score is calculated deterministically by the backend.</p>
    </section>
  );
}
