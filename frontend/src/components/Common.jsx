import React from 'react';

export function Loading({ label = 'LOADING...' }) {
  return <div className="loading-line">{label}</div>;
}

export function ErrorBox({ error, onRetry }) {
  if (!error) return null;
  const message = error.detail || error.message || 'Something went wrong.';
  return (
    <div className="error-box">
      <div>{message}</div>
      {onRetry && (
        <div className="cta-row">
          <button className="cta secondary" onClick={onRetry}>RETRY</button>
        </div>
      )}
    </div>
  );
}

export function EmptyState({ children }) {
  return <div className="empty-state">{children}</div>;
}

// A–Z index shown under the Driver/Team Lookup search bar. `items` are
// { name, letter, status }; `filter` narrows it as the user types.
export function LookupIndex({ items, filter, onPick }) {
  if (!items) return null;
  const q = (filter || '').trim().toLowerCase();
  const shown = q ? items.filter((it) => it.name.toLowerCase().includes(q)) : items;
  const groups = [];
  for (const it of shown) {
    const last = groups[groups.length - 1];
    if (last && last.letter === it.letter) last.items.push(it);
    else groups.push({ letter: it.letter, items: [it] });
  }
  const jump = (letter) => {
    const el = document.getElementById(`lookup-index-${letter}`);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };
  if (shown.length === 0) return <p className="muted">No matches.</p>;
  return (
    <div className="lookup-index">
      <div className="lookup-index-letters">
        {groups.map((g) => (
          <button key={g.letter} className="year-sort-btn" onClick={() => jump(g.letter)}>{g.letter}</button>
        ))}
      </div>
      {groups.map((g) => (
        <div key={g.letter} id={`lookup-index-${g.letter}`} className="lookup-index-group">
          <div className="section-heading">{g.letter}</div>
          <div className="lookup-index-grid">
            {g.items.map((it) => (
              <div key={it.name}>
                <button className="driver-name-link" onClick={() => onPick(it.name)}>{it.name}</button>
                {it.status && it.status !== 'Active' && <span className="muted lookup-index-status"> {it.status}</span>}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}


// Starting lineups: a small yellow dot after the driver of an unchartered
// (open) car.
export function OpenCarDot({ row }) {
  if (!row || !row.entry_status || row.entry_status === 'chartered') return null;
  return <span className="open-car-dot" title="Unchartered (open) car" aria-label="Unchartered car" />;
}
