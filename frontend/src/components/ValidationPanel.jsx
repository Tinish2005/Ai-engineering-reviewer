import { ArrowRight } from 'lucide-react';
import Banner from './Banner';
import CodeCompare from './CodeCompare';
import StatusIcon from './StatusIcon';
import { assessmentBanner, checkTone, deltaTone, formatDelta, humanize, regenerationSummary, sameCode } from '../viewModel';

const CHECK_ICON = { pass: 'check', fail: 'x', warn: 'alert', info: 'info' };

export default function ValidationPanel({ report, refactor, original, view, onView }) {
  if (!refactor) {
    return <div className="empty"><b>No refactor candidate</b><p>Run “Generate refactor” to compare original and candidate code and see validation results.</p></div>;
  }
  const validation = report.validation || {};
  const banner = assessmentBanner(validation.status);
  const regen = regenerationSummary(validation.regeneration);
  const checks = Array.isArray(validation.checks) ? validation.checks : [];
  const identical = validation.status !== 'no_changes' && sameCode(original, report.refactored_code);
  const tone = deltaTone(report.score_delta);
  const lead = (
    <>
      <div><span className="k">Original score</span><div className="val">{report.original_score ?? '—'}</div></div>
      <ArrowRight className="i mut" aria-hidden="true" />
      <div><span className="k">Candidate score</span><div className="val">{report.refactored_score ?? '—'}</div></div>
      <div><span className="k">Difference</span><div className={`val ${tone}`}>{formatDelta(report.score_delta)}</div></div>
    </>
  );
  return (
    <>
      <Banner kind={banner.kind} icon={banner.icon}><b>{banner.label}.</b> {banner.text}{identical && ' The candidate code is identical to the submitted code.'}</Banner>
      <Banner kind="warn" icon="alert"><b>Behavior preservation is not verified.</b> Submitted code is never executed. Static checks cannot prove that the candidate behaves like the original.</Banner>
      <CodeCompare note={false} lead={lead} original={original} candidate={report.refactored_code} view={view} onView={onView} />
      <div className="g2e">
        <section className="card pad">
          <p className="k">Validation checks</p>
          {checks.length
            ? checks.map((check, i) => {
              const t = checkTone(check.status);
              return (
                <div className="chk" key={check.name ?? i}>
                  <span className={t}><StatusIcon name={CHECK_ICON[t]} /></span>
                  <div className="nm"><b>{check.name}</b><span className="lbl">{humanize(check.status)}</span></div>
                  {check.detail && <small>{check.detail}</small>}
                </div>
              );
            })
            : <p className="mut small">No validation checks were returned.</p>}
        </section>
        <section className="card pad">
          <p className="k">Validation-feedback regeneration</p>
          {!regen
            ? <p className="mut">No regeneration information was returned.</p>
            : <p>{regen.attempted ? `Attempted${regen.outcome ? `: ${regen.outcome}` : ''}.` : 'Not attempted.'}</p>}
          {regen?.extras.length > 0 && <div className="kv">{regen.extras.map(([k, v]) => <div key={k}><span className="mut">{k}: </span>{v}</div>)}</div>}
        </section>
      </div>
    </>
  );
}
