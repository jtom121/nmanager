import React, { useEffect, useRef, useState } from 'react';
import { api } from '../api/client';

// Asked before a new game starts: the name its save goes under.
export default function SaveNamePrompt({ busy, onConfirm, onCancel }) {
  const [name, setName] = useState('');
  const [existing, setExisting] = useState([]);
  const input = useRef(null);

  useEffect(() => {
    input.current?.focus();
    api.listSaves().then((rows) => setExisting((rows || []).map((r) => r.slot_name))).catch(() => {});
  }, []);

  const trimmed = name.trim();
  const clash = trimmed && existing.includes(trimmed);
  const submit = () => { if (trimmed && !busy) onConfirm(trimmed); };

  return (
    <div style={{
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)',
      zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1.25rem',
    }} onClick={(e) => { if (e.target === e.currentTarget && !busy) onCancel(); }}>
      <div style={{
        background: 'var(--panel)', border: '1px solid var(--panel-light)',
        borderRadius: '0.6rem', padding: '1.5rem', maxWidth: '26rem', width: '100%',
        boxShadow: '0 1.5rem 3rem rgba(0,0,0,0.45)',
      }}>
        <div className="box-title" style={{ marginBottom: '0.75rem' }}>NAME YOUR SAVE</div>
        <input
          ref={input}
          type="text"
          value={name}
          maxLength={60}
          placeholder="e.g. My Career"
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') submit(); if (e.key === 'Escape' && !busy) onCancel(); }}
          style={{ width: '100%', boxSizing: 'border-box' }}
        />
        {clash && (
          <p className="muted" style={{ color: 'var(--gold)', marginBottom: 0 }}>
            A save named "{trimmed}" already exists and will be overwritten.
          </p>
        )}
        <div className="cta-row" style={{ marginTop: '1rem' }}>
          <button className="cta" onClick={submit} disabled={!trimmed || busy}>
            {busy ? 'STARTING...' : 'START'}
          </button>
          <button className="cta secondary" onClick={onCancel} disabled={busy}>CANCEL</button>
        </div>
      </div>
    </div>
  );
}
