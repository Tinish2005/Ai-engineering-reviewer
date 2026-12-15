import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

// Chart only; the surrounding history card and table live in HistoryPanel.
export default function HistoryChart({ history = [] }) {
  if (!history.length) return null;
  const latest = history.at(-1)?.rubric;
  const chart = history.filter(row => row.rubric === latest).map((row, index) => ({ ...row, sequence: index + 1 }));
  return (
    <div className="chartwrap">
      <p className="mut small" style={{ marginBottom: 8 }}>Chart shows rubric {latest} only. Refactor points represent candidate scores, not acceptance.</p>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={chart} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#E4E1D6" />
          <XAxis dataKey="sequence" stroke="#656761" tick={{ fontSize: 11 }} />
          <YAxis domain={[0, 100]} stroke="#656761" tick={{ fontSize: 11 }} />
          <Tooltip contentStyle={{ background: '#FCFBF8', borderColor: '#DCDAD2', fontSize: 12 }} labelFormatter={n => `Analysis ${n}`} formatter={v => [v, 'Score']} />
          <Line type="linear" dataKey="score" stroke="#397D78" strokeWidth={2} dot={{ r: 3, fill: '#397D78', stroke: '#397D78' }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
