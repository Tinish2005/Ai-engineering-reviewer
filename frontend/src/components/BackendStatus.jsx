import { Check, Clock, TriangleAlert } from 'lucide-react';

export default function BackendStatus({ status, onRecheck }) {
  if (status === 'ready') {
    return <div className="bn backend-status backend-ready" role="status"><Check className="i" aria-hidden="true" /><span><b>Server ready.</b> You can review or refactor code.</span></div>;
  }
  if (status === 'unavailable') {
    return <div className="bn backend-status b-bad" role="status"><TriangleAlert className="i" aria-hidden="true" /><div><b>Backend not responding.</b> The server did not become ready within two minutes. Your code is safe in the editor. <button type="button" className="btn sm" onClick={onRecheck}>Check again</button></div></div>;
  }
  return <div className="bn backend-status b-warn" role="status"><Clock className="i" aria-hidden="true" /><div><b>{status === 'checking' ? 'Checking backend…' : 'Waiting for backend to wake up…'}</b> Render may need about a minute to start an idle server. You can edit code while we check. Review and refactor will become available automatically when the health check succeeds.</div></div>;
}
