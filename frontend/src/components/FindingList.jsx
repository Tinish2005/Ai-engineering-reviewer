import { Fragment } from 'react';
import { severityClass } from '../viewModel';

export function Finding({ finding }) {
  const sev = severityClass(finding.severity);
  const line = finding.location?.line;
  const rows = [['Reason', finding.reason], ['Impact', finding.impact], ['Recommendation', finding.recommendation]].filter(([, v]) => v);
  return (
    <article className={`f s-${sev}`}>
      <div className="t">
        <span className={`tag s-${sev}`}>{finding.severity || 'unknown'}</span>
        <h3>{finding.title}</h3>
        {line > 0 && <span className="ln">line {line}</span>}
      </div>
      {rows.length > 0 && <dl>{rows.map(([label, value]) => <Fragment key={label}><dt>{label}</dt><dd>{value}</dd></Fragment>)}</dl>}
    </article>
  );
}

export function FindingSection({ title, findings = [], coverage }) {
  return (
    <section className="card">
      <div className="sec">
        <h2>{title}</h2><span className="cnt">{findings.length}</span>
        {coverage != null && <span className="mut small">Docstring coverage: {coverage}%</span>}
      </div>
      {findings.length
        ? findings.map((finding, i) => <Finding key={i} finding={finding} />)
        : <p className="nonefound">No findings reported by this analyzer. This does not establish safety or correctness.</p>}
    </section>
  );
}

export default function FindingList({ title, findings = [], docstring_coverage_pct }) {
  return <FindingSection title={title} findings={findings} coverage={docstring_coverage_pct} />;
}
