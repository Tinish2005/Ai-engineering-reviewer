import { useEffect, useRef, useState } from 'react';
import { Copy } from 'lucide-react';

const VIEWS = [['split', 'Side by side'], ['orig', 'Original'], ['cand', 'Candidate']];

function CodePane({ label, text }) {
  const [state, setState] = useState('');
  const timer = useRef();
  useEffect(() => () => clearTimeout(timer.current), []);
  async function copy() {
    try {
      if (!navigator.clipboard) throw new Error('unavailable');
      await navigator.clipboard.writeText(text);
      setState('Copied');
    } catch { setState('Copy unavailable'); }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setState(''), 2500);
  }
  return (
    <div>
      <div className="ch">
        <span>{label}</span>
        <span className="bar">
          <span className="copied" role="status">{state}</span>
          <button type="button" className="btn dk sm" onClick={copy}><Copy className="i" aria-hidden="true" />Copy code</button>
        </span>
      </div>
      <pre tabIndex={0} aria-label={`${label} source`}>{text.split(/\r?\n/).map((line, i) => <span className="cl" key={i}>{line || ' '}</span>)}</pre>
    </div>
  );
}

export default function CodeCompare({ title, lead, original = '', candidate = '', view, onView, note = true }) {
  return (
    <section className="card">
      <div className="bar scorebar">
        {lead || <h2>{title}</h2>}
        <div className="seg sp" role="group" aria-label="Code view">
          {VIEWS.map(([key, text]) => <button key={key} type="button" aria-pressed={view === key} onClick={() => onView(key)}>{text}</button>)}
        </div>
      </div>
      <div className={`cmp${view === 'split' ? '' : ' one'}`}>
        {view !== 'cand' && <CodePane label="Original" text={original} />}
        {view !== 'orig' && <CodePane label="Candidate (refactored)" text={candidate} />}
      </div>
      {note && <p className="cmpnote">Behavior preservation is not verified. No submitted code was executed.</p>}
    </section>
  );
}
