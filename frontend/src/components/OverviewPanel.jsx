import { ArrowRight } from 'lucide-react';
import A2UIRenderer from './A2UIRenderer';
import Banner from './Banner';
import CodeCompare from './CodeCompare';
import { componentRegistry } from '../registry/componentRegistry';
import { assessmentBanner, deltaTone, formatDelta, regenerationSummary, sameCode } from '../viewModel';

export function RefactorSummary({ report, original, onOpenCode }) {
  const banner = assessmentBanner(report.validation?.status);
  const regen = regenerationSummary(report.validation?.regeneration);
  const identical = report.validation?.status !== 'no_changes' && sameCode(original, report.refactored_code);
  return (
    <section className="card pad" style={{ display: 'grid', gap: 10 }}>
      <Banner kind={banner.kind} icon={banner.icon}><b>{banner.label}.</b> {banner.text}</Banner>
      {identical && <p className="mut small">The candidate code is identical to the submitted code.</p>}
      <div className="bar">
        <span className="mut">Original <b className="mono" style={{ color: 'var(--ink)' }}>{report.original_score ?? '—'}</b></span>
        <ArrowRight className="i" aria-hidden="true" />
        <span className="mut">Candidate <b className="mono" style={{ color: 'var(--ink)' }}>{report.refactored_score ?? '—'}</b></span>
        <span className="mono" style={{ color: deltaTone(report.score_delta) === 'positive' ? 'var(--pass)' : deltaTone(report.score_delta) === 'negative' ? 'var(--fail)' : 'var(--mut)' }} aria-label="Score change">{formatDelta(report.score_delta)}</span>
        <button type="button" className="btn sm sp" onClick={onOpenCode}>View refactored code and validation <ArrowRight className="i" aria-hidden="true" /></button>
      </div>
      {regen?.attempted && <p className="mut small">Validation-feedback retry: {regen.outcome ?? 'attempted'}</p>}
    </section>
  );
}

export default function OverviewPanel({ report, refactor, review, original, view, onView, onOpenCode }) {
  const comps = review?.components || [];
  const byType = type => comps.filter(c => c.type === type);
  const left = [...byType('metric_card'), ...byType('complexity_card')];
  const ai = byType('ai_summary');
  const unknown = comps.filter(c => !componentRegistry[c.type]);
  return (
    <>
      {refactor && <RefactorSummary report={report} original={original} onOpenCode={onOpenCode} />}
      {refactor && <CodeCompare title="Original vs refactored code" original={original} candidate={report.refactored_code} view={view} onView={onView} />}
      <A2UIRenderer components={byType('score_card')} />
      {(left.length > 0 || ai.length > 0) && (
        <div className={left.length > 0 && ai.length > 0 ? 'g2' : undefined}>
          {left.length > 0 && <div className="col"><A2UIRenderer components={left} extraProps={{ complexity_card: { showFindings: false } }} /></div>}
          {ai.length > 0 && <div className="col"><A2UIRenderer components={ai} /></div>}
        </div>
      )}
      {unknown.length > 0 && <A2UIRenderer components={unknown} />}
    </>
  );
}
