import { useState } from 'react';
import { FindingSection } from './FindingList';
import { SEVERITIES, filterSections, findingSections, severityCounts } from '../viewModel';

export default function FindingsPanel({ components }) {
  const [severity, setSeverity] = useState('all');
  const [category, setCategory] = useState('all');
  const sections = findingSections(components);
  const counts = severityCounts(sections);
  const visible = filterSections(sections, severity, category);
  if (!sections.length) return <div className="empty"><b>No findings sections were returned for this analysis.</b></div>;
  return (
    <>
      <div className="bar">
        <span className="k" style={{ margin: 0 }}>Severity</span>
        <div className="seg cap" role="group" aria-label="Severity filter">
          {['all', ...SEVERITIES].map(s => <button key={s} type="button" aria-pressed={severity === s} onClick={() => setSeverity(s)}>{s} {counts[s]}</button>)}
        </div>
        <span className="k" style={{ margin: '0 0 0 8px' }}>Category</span>
        <div className="seg cap" role="group" aria-label="Category filter">
          <button type="button" aria-pressed={category === 'all'} onClick={() => setCategory('all')}>All {counts.all}</button>
          {sections.map(s => <button key={s.index} type="button" aria-pressed={String(category) === String(s.index)} onClick={() => setCategory(String(s.index))}>{s.title} {s.findings.length}</button>)}
        </div>
      </div>
      {visible.length
        ? visible.map(s => <FindingSection key={s.index} title={s.title} findings={s.findings} coverage={s.coverage} />)
        : <div className="empty"><b>No findings match these filters.</b></div>}
    </>
  );
}
