import { metricRows } from '../viewModel';

export default function MetricCard({ title, data }) {
  const rows = metricRows(data);
  return (
    <section className="card pad">
      <p className="k">{title || 'Code metrics'}</p>
      <div className="tw">
        <table className="nl"><tbody>{rows.map(r => <tr key={r.key}><td>{r.label}</td><td className="num">{r.value}</td></tr>)}</tbody></table>
      </div>
    </section>
  );
}
