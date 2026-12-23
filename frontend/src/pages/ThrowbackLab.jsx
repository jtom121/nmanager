import React, { useRef, useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import NumberBadge from '../components/NumberBadge';
import SortTable from '../components/SortTable';

// Editor -> Throwback Lab: custom throwback schemes for the Southern 500,
// saved app-wide (every league uses them). The league's own past schemes are
// still collected automatically; they're listed read-only at the bottom.

const BLANK = { id: null, number: '', year: '', driver: '', colors: { bg: '#ffffff', border: '#1a3fa0', text: '#1a3fa0' } };
const COLOR_FIELDS = [
  { key: 'bg', label: 'Background' },
  { key: 'border', label: 'Border' },
  { key: 'text', label: 'Number' },
];

function downloadJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function ThrowbackForm({ initial, onSave, onCancel, saving }) {
  const [form, setForm] = useState(initial);
  const set = (patch) => setForm((f) => ({ ...f, ...patch }));
  const setColor = (key, value) => setForm((f) => ({ ...f, colors: { ...f.colors, [key]: value } }));
  return (
    <div className="box" style={{ marginBottom: '1rem' }}>
      <div className="section-heading" style={{ marginTop: 0 }}>{form.id ? 'EDIT THROWBACK' : 'NEW THROWBACK'}</div>
      <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', alignItems: 'flex-end', marginBottom: '0.75rem' }}>
        <NumberBadge number={form.number || '#'} colors={form.colors} size="xl" />
        <label>Car #<br />
          <input type="text" inputMode="numeric" maxLength={3} value={form.number} style={{ width: '4.5rem' }}
            onChange={(e) => set({ number: e.target.value.replace(/[^0-9]/g, '') })} />
        </label>
        <label>Year<br />
          <input type="number" min={1900} max={2999} value={form.year} style={{ width: '6rem' }}
            onChange={(e) => set({ year: e.target.value })} />
        </label>
        <label style={{ flex: '1 1 12rem' }}>Driver<br />
          <input type="text" autoComplete="off" value={form.driver} maxLength={60} style={{ width: '100%' }}
            onChange={(e) => set({ driver: e.target.value })} />
        </label>
      </div>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
        {COLOR_FIELDS.map(({ key, label }) => (
          <label key={key} style={{ display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
            {label}
            <input type="color" value={form.colors[key]} onChange={(e) => setColor(key, e.target.value)} />
            <input type="text" value={form.colors[key]} maxLength={7} style={{ width: '7rem' }}
              onChange={(e) => setColor(key, e.target.value.trim())} />
          </label>
        ))}
      </div>
      <div className="cta-row">
        <button className="cta" disabled={saving} onClick={() => onSave(form)}>{form.id ? 'SAVE CHANGES' : 'ADD THROWBACK'}</button>
        {onCancel && <button className="cta secondary" onClick={onCancel}>CANCEL</button>}
      </div>
    </div>
  );
}

export default function ThrowbackLab() {
  const { data, error, loading, refetch } = useApiData(() => api.throwbackLab(), []);
  const [editing, setEditing] = useState(null); // a throwback being edited, or BLANK-based draft
  const [formKey, setFormKey] = useState(0);
  const [message, setMessage] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [filter, setFilter] = useState('');
  const fileRef = useRef(null);

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  const throwbacks = data?.throwbacks || [];
  const league = data?.league || [];
  const base = data?.base || [];
  const q = filter.trim().toLowerCase();
  const matches = (t) => !q || String(t.number) === q.replace('#', '') || (t.driver || '').toLowerCase().includes(q) || String(t.year || '') === q;

  const run = async (fn, okText) => {
    setSaving(true); setActionError(null); setMessage(null);
    try {
      const result = await fn();
      await refetch();
      setMessage(typeof okText === 'function' ? okText(result) : okText);
      return true;
    } catch (err) {
      setActionError(err);
      return false;
    } finally {
      setSaving(false);
    }
  };

  const save = async (form) => {
    const body = { ...form, year: form.year === '' ? null : Number(form.year) };
    const ok = await run(() => (form.id ? api.throwbackLabUpdate(body) : api.throwbackLabAdd(body)),
      form.id ? 'Throwback updated.' : `Added a #${form.number} throwback.`);
    if (ok) { setEditing(null); setFormKey((k) => k + 1); }
  };

  const startNew = (prefill) => { setEditing({ ...BLANK, ...prefill, id: null }); setFormKey((k) => k + 1); window.scrollTo?.(0, 0); };

  const exportFile = () => {
    downloadJson(`nmanager-throwbacks-${Date.now()}.json`, {
      type: data.export_type,
      version: 1,
      throwbacks: throwbacks.map(({ number, year, driver, colors }) => ({ number, year, driver, colors })),
    });
  };

  const importFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    let parsed;
    try {
      parsed = JSON.parse(await file.text());
    } catch {
      setActionError(new Error("That file isn't valid JSON.")); setMessage(null);
      return;
    }
    await run(() => api.throwbackLabImport(Array.isArray(parsed) ? { throwbacks: parsed } : parsed),
      (r) => `Imported ${r.imported.added} throwback${r.imported.added === 1 ? '' : 's'}${r.imported.skipped ? ` (${r.imported.skipped} skipped as duplicates or invalid)` : ''}.`);
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">THROWBACK LAB</div>
        <p className="muted" style={{ marginTop: 0 }}>Schemes here are used on throwback weekends (the Southern 500 by default) in every league.</p>
        <div className="cta-row" style={{ flexWrap: 'wrap' }}>
          <button className="cta" onClick={() => startNew({})}>NEW THROWBACK</button>
          <button className="cta secondary" onClick={exportFile} disabled={throwbacks.length === 0}>EXPORT</button>
          <button className="cta secondary" onClick={() => fileRef.current?.click()}>IMPORT</button>
          <input ref={fileRef} type="file" accept="application/json,.json" style={{ display: 'none' }} onChange={importFile} />
        </div>
        {message && <p style={{ color: 'var(--green)' }}>{message}</p>}
        <ErrorBox error={actionError} />
      </div>

      {editing && (
        <ThrowbackForm key={formKey} initial={editing} saving={saving}
          onSave={save} onCancel={() => setEditing(null)} />
      )}

      <div className="box">
        <div className="box-title">YOUR THROWBACKS ({throwbacks.length})</div>
        <input type="text" placeholder="Filter by number, driver, or year..." value={filter}
          onChange={(e) => setFilter(e.target.value)} style={{ width: '100%', marginBottom: '0.75rem' }} />
        {throwbacks.length === 0 ? (
          <p className="muted">No custom throwbacks yet.</p>
        ) : (
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>#</th><th>Year</th><th>Driver</th><th>Colors</th><th></th></tr></thead>
              <tbody>
                {throwbacks.filter(matches).map((t) => (
                  <tr key={t.id}>
                    <td><NumberBadge number={t.number} colors={t.colors} size="sm" /></td>
                    <td>{t.year}</td>
                    <td>{t.driver}</td>
                    <td className="muted" style={{ fontSize: '0.85rem' }}>{t.colors.bg} / {t.colors.border} / {t.colors.text}</td>
                    <td>
                      <div className="cta-row" style={{ margin: 0, flexWrap: 'nowrap' }}>
                        <button className="cta secondary" onClick={() => { setEditing({ ...t, year: String(t.year) }); setFormKey((k) => k + 1); window.scrollTo?.(0, 0); }}>EDIT</button>
                        <button className="cta danger" disabled={saving}
                          onClick={() => run(() => api.throwbackLabDelete(t.id), `Deleted the ${t.year} #${t.number} throwback.`)}>DELETE</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        )}
      </div>

      <div className="box">
        <div className="box-title">BUILT INTO THE GAME ({base.length})</div>
        <div className="table-scroll">
          <SortTable>
            <thead><tr><th>#</th><th>Year</th><th>Driver</th><th></th></tr></thead>
            <tbody>
              {base.filter(matches).map((t, i) => (
                <tr key={`base-${t.number}-${t.year}-${i}`}>
                  <td><NumberBadge number={t.number} colors={t.colors} size="sm" /></td>
                  <td>{t.year}</td>
                  <td>{t.driver}</td>
                  <td>
                    <button className="cta secondary" style={{ margin: 0 }}
                      onClick={() => startNew({ number: String(t.number), year: String(t.year), driver: t.driver, colors: { ...t.colors } })}>
                      COPY TO LAB
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </SortTable>
        </div>
      </div>

      {data?.league && (
        <div className="box">
          <div className="box-title">BUILT BY THIS LEAGUE ({league.length})</div>
          <p className="muted" style={{ marginTop: 0 }}>Collected automatically by this league (this save only).</p>
          {league.length === 0 ? (
            <p className="muted">None yet.</p>
          ) : (
            <div className="table-scroll">
              <SortTable>
                <thead><tr><th>#</th><th>Year</th><th>Driver</th><th></th></tr></thead>
                <tbody>
                  {league.filter(matches).map((t, i) => (
                    <tr key={`${t.number}-${i}`}>
                      <td><NumberBadge number={t.number} colors={t.colors} size="sm" /></td>
                      <td>{t.year ?? <span className="muted">—</span>}</td>
                      <td>{t.driver ?? <span className="muted">—</span>}</td>
                      <td>
                        <button className="cta secondary" style={{ margin: 0 }}
                          onClick={() => startNew({ number: String(t.number), year: t.year ? String(t.year) : '', driver: t.driver || '', colors: { ...t.colors } })}>
                          COPY TO LAB
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
