import { complexityRows } from '../viewModel';
import { Finding } from './FindingList';

export default function ComplexityCard({ title, verdict, cyclomatic_max, cognitive_max, per_function_cyclomatic, per_function_cognitive, findings = [], note, showFindings = true }) {
  const rows = complexityRows(per_function_cyclomatic, per_function_cognitive);
  const fileLevel = note?.includes('File-level lexical estimate');
  const boxes = [[fileLevel ? 'Cyclomatic file estimate' : 'Cyclomatic maximum', cyclomatic_max], [fileLevel ? 'Cognitive file estimate' : 'Cognitive maximum', cognitive_max], ['Verdict', verdict]];
  return (
    <section className="card pad">
      <p className="k">{title}</p>
      <div className="der">{boxes.map(([k, v]) => <div key={k}><div className="v">{v ?? '—'}</div><div className="l">{k}</div></div>)}</div>
      {note && <p className="mut small" style={{ marginTop: 8 }}>{note}</p>}
      {rows.length > 0 && (
        <div className="tw" style={{ marginTop: 8 }}>
          <table>
            <thead><tr><th>Scope</th><th className="num">Line</th><th className="num">Cyclomatic</th><th className="num">Cognitive</th></tr></thead>
            <tbody>{rows.map((r, i) => <tr key={i}><td className="mono">{r.name}</td><td className="num">{r.line ?? '—'}</td><td className="num">{r.cyclomatic ?? '—'}</td><td className="num">{r.cognitive ?? '—'}</td></tr>)}</tbody>
          </table>
        </div>
      )}
      {showFindings && findings.length > 0 && <div style={{ marginTop: 8 }}>{findings.map((finding, i) => <Finding key={i} finding={finding} />)}</div>}
    </section>
  );
}
