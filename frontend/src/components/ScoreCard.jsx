import { percent } from '../viewModel';

const tone = v => (v >= 80 ? 'var(--pass)' : v >= 60 ? 'var(--acc)' : v >= 30 ? '#B8862A' : 'var(--critical)');
const show = v => (v === undefined ? '—' : v === null ? 'none' : v);

// Every number below is supplied by the backend; nothing is calculated or defaulted here.
export default function ScoreCard({ overall, verdict, categories = [], scoring_version, weighted_score, score_cap, notes = [] }) {
  const final = percent(overall);
  const raw = percent(weighted_score);
  const cap = percent(score_cap);
  return (
    <section className="card score" aria-label="Engineering score">
      <div className="sl">
        <p className="k">Engineering score</p>
        <div className="big">{overall ?? '—'}<small> /100</small></div>
        <div className="vd">{verdict || 'Unknown'}</div>
        <p className="hint">Heuristic score, not proof of correctness.</p>
        <div className="rv">Rubric {scoring_version ?? 'unknown'} · deterministic</div>
      </div>
      <div className="sr">
        <div className="der" aria-label="Score derivation">
          <div><div className="v">{weighted_score ?? '—'}</div><div className="l">Weighted raw</div></div>
          <div className="a" aria-hidden="true">→</div>
          <div><div className="v">{show(score_cap)}</div><div className="l">Applicable cap</div></div>
          <div className="a" aria-hidden="true">→</div>
          <div className="fin"><div className="v">{overall ?? '—'}</div><div className="l">Final score</div></div>
        </div>
        {(final !== null || raw !== null) && (
          <div className="scale" role="img" aria-label={`Score scale: raw ${weighted_score ?? 'unavailable'}, cap ${show(score_cap)}, final ${overall ?? 'unavailable'}`}>
            <div className="tr" />
            {final !== null && <div className="fl" style={{ width: `${final}%`, background: tone(final) }} />}
            {cap !== null && <div className="mk cap" style={{ left: `${cap}%` }}><span>cap {score_cap}</span><i /></div>}
            {raw !== null && <div className="mk b" style={{ left: `${Math.min(Math.max(raw, 8), 90)}%` }}>raw {weighted_score}</div>}
            <span className="tk0" style={{ left: 0 }}>0</span><span className="tk0" style={{ right: 0 }}>100</span>
          </div>
        )}
        <div>
          <p className="k">Score limitations</p>
          {notes.length > 0
            ? <ul className="reasons">{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
            : <span className="mut small">No score limitation notes were returned.</span>}
        </div>
        {categories.length > 0 && (
          <div className="tw">
            <table className="nl">
              <thead><tr><th>Category</th><th className="num">Weight</th><th style={{ width: '40%' }}>Score</th></tr></thead>
              <tbody>
                {categories.map((c, i) => {
                  const score = percent(c.score);
                  return (
                    <tr key={c.name ?? i}>
                      <td>{c.name}</td>
                      <td className="num">{c.weight_pct != null ? `${c.weight_pct}%` : '—'}</td>
                      <td>{score === null ? <span className="mut">Unavailable</span> : <div className="barrow"><div className="mini"><i style={{ width: `${score}%` }} /></div><span className="num">{c.score}</span></div>}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
