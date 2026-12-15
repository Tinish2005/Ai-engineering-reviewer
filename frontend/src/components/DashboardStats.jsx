// Renders only values supplied by the caller (browser history and the current backend report).
export default function DashboardStats({ items = [] }) {
  return (
    <section className="card stats" aria-label="Workspace statistics">
      {items.map(([label, value]) => (
        <div className="stat" key={label}><span className="v">{value}</span><span className="l">{label}</span></div>
      ))}
    </section>
  );
}
