import { Check, X, TriangleAlert, Info, Minus } from 'lucide-react';

const icons = { check: Check, x: X, alert: TriangleAlert, info: Info, minus: Minus };

export default function StatusIcon({ name }) {
  const Icon = icons[name] || Info;
  return <Icon className="i" aria-hidden="true" />;
}
