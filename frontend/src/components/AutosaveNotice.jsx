import React from 'react';

/**
 * One-line note after a season finishes, when autosave (Settings) saved the
 * game. `autosave` is the backend's {saved, slot_name, error} or undefined
 * when autosave is off / no season finished.
 */
export default function AutosaveNotice({ autosave }) {
  if (!autosave) return null;
  if (!autosave.saved) {
    return <p className="muted" style={{ fontSize: '0.9rem' }}>Autosave failed: {autosave.error || 'unknown error'}. Save manually from the Saves page.</p>;
  }
  return <p className="muted" style={{ fontSize: '0.9rem' }}>Game autosaved to “{autosave.slot_name}”.</p>;
}
