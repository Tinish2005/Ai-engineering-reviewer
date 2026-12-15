import { useState } from "react";
import { Download } from "lucide-react";
import { downloadReport } from "../api/reviewApi";

export default function ExportButtons({ report, label }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (!report) return null;
  async function handleExport(format) {
    setBusy(true);
    setError("");
    try { await downloadReport(format, report); }
    catch { setError("Export failed. Please retry."); }
    finally { setBusy(false); }
  }
  return (
    <div className="bar sp" role="group" aria-label={`Export ${label}`}>
      {[["pdf", "PDF"], ["json", "JSON"], ["markdown", "Markdown"]].map(([format, title]) => (
        <button key={format} type="button" className="btn sm export-btn" disabled={busy} onClick={() => handleExport(format)}>
          <Download className="i" aria-hidden="true" />Export {title}
        </button>
      ))}
      {error && <span role="alert" className="small" style={{ color: 'var(--fail)' }}>{error}</span>}
    </div>
  );
}
