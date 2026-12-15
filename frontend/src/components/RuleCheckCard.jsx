import { Finding } from './FindingList';
import StatusIcon from './StatusIcon';
import { humanize, ruleCounts } from '../viewModel';

const STATUS = { pass: ['pass', 'check', 'Pass'], fail: ['fail', 'x', 'Fail'], not_checked: ['nc', 'minus', 'Not checked'] };

export default function RuleCheckCard(card) {
  const { title, results = [] } = card;
  const counts = ruleCounts(card);
  return (
    <section className="card">
      <div className="sec">
        <h2>{title || 'Company policies'}</h2>
        <span className="mut small">{counts.checked} checked · {counts.passed ?? '—'} passed · {counts.failed ?? '—'} failed · {counts.notChecked} not checked</span>
      </div>
      {results.map((r, i) => {
        const findings = Array.isArray(r.findings) ? r.findings.filter(f => f && typeof f === 'object' && (f.title || f.reason || f.impact || f.recommendation)) : [];
        const [cls, icon, label] = STATUS[r.status] || ['info', 'info', humanize(r.status) || 'Unknown'];
        return (
          <div className="rule" key={r.rule ?? i}>
            <div className="rh">
              <b>{r.rule}</b>
              <span className="mut small">Threshold <span className="mono" style={{ color: 'var(--ink)' }}>{String(r.threshold ?? '—')}</span></span>
              <span className={`st ${cls}`}><StatusIcon name={icon} />{label}</span>
            </div>
            {findings.map((finding, j) => <Finding key={j} finding={finding} />)}
            {!findings.length && r.status === 'fail' && <p className="rnote">{r.reason || 'Rule failed; detailed findings were not returned.'}</p>}
            {!findings.length && r.status === 'not_checked' && <p className="rnote">{r.reason || 'This rule was not evaluated.'} Not checked is never reported as a pass.</p>}
          </div>
        );
      })}
    </section>
  );
}
