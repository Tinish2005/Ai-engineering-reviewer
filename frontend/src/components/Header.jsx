import { Info } from 'lucide-react';

export default function Header() {
  return (
    <header className="top">
      <div className="logo">
        <img src={`${import.meta.env.BASE_URL}reviewer-logo.png`} alt="" width="52" height="52" />
      </div>
      <div className="brand-copy">
        <div className="brand-kicker">Engineering workspace <span>· MCP</span></div>
        <h1>AI Engineering Reviewer</h1>
        <p>Static analysis, AI-assisted refactoring and engineering reports</p>
      </div>
      <div className="note">
        <Info className="i" aria-hidden="true" />
        <span>Static analysis only, not a runtime verifier: code is never executed. Scores are heuristic and do not prove correctness.</span>
      </div>
    </header>
  );
}
