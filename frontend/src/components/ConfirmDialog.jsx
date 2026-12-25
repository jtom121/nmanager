import React, { useState } from 'react';

/**
 * A reusable Yes/No confirmation popup, with an optional "Disable this
 * message" checkbox that persists to localStorage (via skipStorageKey) so
 * the user can opt out of being asked again for this specific action.
 * Render conditionally: <ConfirmDialog open={showConfirm} ... />.
 */
export default function ConfirmDialog({ open, message, onConfirm, onCancel, skipStorageKey, skipLabel = 'Disable this message', confirmLabel = 'YES', cancelLabel = 'NO' }) {
  const [dontAskAgain, setDontAskAgain] = useState(false);
  if (!open) return null;

  const handleConfirm = () => {
    if (dontAskAgain && skipStorageKey) {
      try { localStorage.setItem(skipStorageKey, 'true'); } catch { /* ignore */ }
    }
    onConfirm();
  };

  const handleOverlayClick = (e) => {
    if (e.target === e.currentTarget) onCancel();
  };

  return (
    <div className="modal-overlay" onClick={handleOverlayClick}>
      <div className="modal-card" style={{ maxWidth: '22.5rem' }}>
        <p style={{ marginTop: 0 }}>{message}</p>
        {skipStorageKey && (
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.375rem', fontSize: '0.9rem', marginBottom: '0.75rem' }}>
            <input type="checkbox" checked={dontAskAgain} onChange={(e) => setDontAskAgain(e.target.checked)} />
            {skipLabel}
          </label>
        )}
        <div className="cta-row">
          <button className="cta" onClick={handleConfirm}>{confirmLabel}</button>
          <button className="cta secondary" onClick={onCancel}>{cancelLabel}</button>
        </div>
      </div>
    </div>
  );
}

/** Whether the user previously checked "Disable this message" for skipStorageKey. */
export function isConfirmSkipped(skipStorageKey) {
  try {
    return localStorage.getItem(skipStorageKey) === 'true';
  } catch {
    return false;
  }
}
