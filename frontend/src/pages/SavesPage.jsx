import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import SaveNamePrompt from '../components/SaveNamePrompt';
import ConfirmDialog from '../components/ConfirmDialog';
import SortTable from '../components/SortTable';

function formatTimestamp(iso) {
  try {
    const d = new Date(iso);
    return d.toLocaleString();
  } catch {
    return iso;
  }
}

/** Asked before a save replaces a league with unsaved progress. */
function LoadPrompt({ slot, status, saves, busy, error, onSaveFirst, onLoad, onCancel }) {
  const own = status.slot_name;
  const where = status.race >= status.races ? `${status.year}, season complete` : `${status.year}, race ${status.race + 1} of ${status.races}`;
  const reloading = own === slot;
  let name = own;
  if (!name) {
    const taken = new Set((saves || []).map((s) => s.slot_name));
    name = `League ${status.year}`;
    for (let n = 2; taken.has(name); n += 1) name = `League ${status.year} (${n})`;
  }
  return (
    <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget && !busy) onCancel(); }}>
      <div className="modal-card" style={{ maxWidth: '28rem' }}>
        <div className="box-title">UNSAVED PROGRESS</div>
        <p style={{ marginTop: 0 }}>
          {reloading
            ? `This goes back to your last save of "${slot}". Everything since then is lost. You're now at ${where}.`
            : `Your current league (${where}) has progress that isn't saved. Loading "${slot}" replaces it.`}
        </p>
        <ErrorBox error={error} />
        <div className="cta-row">
          {!reloading && <button className="cta" disabled={busy} onClick={() => onSaveFirst(name)}>{busy ? 'WORKING...' : 'SAVE, THEN LOAD'}</button>}
          <button className="cta danger" disabled={busy} onClick={onLoad}>{reloading ? 'GO BACK TO THE SAVE' : "DON'T SAVE"}</button>
          <button className="cta secondary" disabled={busy} onClick={onCancel}>CANCEL</button>
        </div>
        {!reloading && <p className="muted small-text" style={{ marginBottom: 0 }}>It's saved as "{name}".</p>}
      </div>
    </div>
  );
}

export default function SavesPage() {
  const navigate = useNavigate();
  const { hasActiveLeague, loadLeague, startNewLeague } = useGame();
  const { data: saves, error, loading, refetch } = useApiData(() => api.listSaves(), []);

  const { data: status, refetch: refetchStatus } = useApiData(() => api.saveStatus(), []);
  const [askLoad, setAskLoad] = useState(null);
  const [askDelete, setAskDelete] = useState(null);

  const [saveName, setSaveName] = useState('');
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const [loadingSlot, setLoadingSlot] = useState(null);
  const [loadError, setLoadError] = useState(null);

  const [deletingSlot, setDeletingSlot] = useState(null);
  const [exportingSlot, setExportingSlot] = useState(null);
  const [importing, setImporting] = useState(false);
  const [importError, setImportError] = useState(null);
  const [importDone, setImportDone] = useState(null);
  const importInput = React.useRef(null);

  const [confirmingNewGame, setConfirmingNewGame] = useState(false);
  const [startingNewGame, setStartingNewGame] = useState(false);

  const [namingNewGame, setNamingNewGame] = useState(false);
  const handleNewGame = () => setNamingNewGame(true);

  const startNamedGame = async (name) => {
    setStartingNewGame(true);
    try {
      await startNewLeague({ save_name: name });
      navigate('/');
    } catch (err) {
      setLoadError(err);
    } finally {
      setStartingNewGame(false);
      setConfirmingNewGame(false);
      setNamingNewGame(false);
    }
  };

  const handleSave = async (slot = saveName) => {
    if (!slot.trim()) return;
    setSaving(true);
    setSaveError(null);
    setSaveSuccess(false);
    try {
      await api.saveGame(slot.trim());
      setSaveSuccess(true);
      setSaveName('');
      refetch();
      refetchStatus();
    } catch (err) {
      setSaveError(err);
    } finally {
      setSaving(false);
    }
  };

  const handleLoad = async (slotName) => {
    setLoadingSlot(slotName);
    setLoadError(null);
    try {
      await loadLeague(slotName);
      navigate('/');
    } catch (err) {
      setLoadError(err);
    } finally {
      setLoadingSlot(null);
    }
  };

  // Replacing a league that has unsaved progress asks first.
  const askThenLoad = async (slotName) => {
    const now = await api.saveStatus().catch(() => null);
    if (now?.active && now.unsaved) setAskLoad({ slot: slotName, status: now });
    else handleLoad(slotName);
  };
  const saveThenLoad = async (name) => {
    setLoadingSlot(askLoad.slot);
    setLoadError(null);
    try {
      await api.saveGame(name);
    } catch (err) {
      setLoadError(err);
      setLoadingSlot(null);
      return;
    }
    await handleLoad(askLoad.slot);
    setAskLoad(null);
  };

  const handleDelete = async (slotName) => {
    setDeletingSlot(slotName);
    try {
      await api.deleteSave(slotName);
      refetch();
    } catch (err) {
      setLoadError(err);
    } finally {
      setDeletingSlot(null);
    }
  };

  // A save as a file: a backup, or a way to move a league to another
  // device (Import Save there).
  const handleExport = async (slotName) => {
    setExportingSlot(slotName);
    setLoadError(null);
    try {
      const bytes = await api.exportSave(slotName);
      const blob = new Blob([bytes], { type: 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${slotName.replace(/[^\w\- ]+/g, '').trim() || 'league'}.nmsave`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (err) {
      setLoadError(err);
    } finally {
      setExportingSlot(null);
    }
  };

  const handleImportFile = async (event) => {
    const file = event.target.files && event.target.files[0];
    event.target.value = '';
    if (!file) return;
    setImporting(true);
    setImportError(null);
    setImportDone(null);
    try {
      const bytes = await file.arrayBuffer();
      const base = (file.name.replace(/(\.nmsave)?(\.json)?$/i, '') || 'Imported League').trim();
      const taken = new Set((saves || []).map((x) => x.slot_name));
      let name = base;
      for (let n = 2; taken.has(name); n += 1) name = `${base} (${n})`;
      await api.importSave(name, bytes);
      setImportDone(name);
      refetch();
    } catch (err) {
      setImportError(err);
    } finally {
      setImporting(false);
    }
  };

  return (
    <div>
      {askLoad && (
        <LoadPrompt slot={askLoad.slot} status={askLoad.status} saves={saves} busy={!!loadingSlot} error={loadError}
          onSaveFirst={saveThenLoad} onLoad={async () => { await handleLoad(askLoad.slot); setAskLoad(null); }}
          onCancel={() => setAskLoad(null)} />
      )}
      <ConfirmDialog open={!!askDelete} message={`Delete the save "${askDelete}"? You can't get it back.`}
        onConfirm={() => { const slot = askDelete; setAskDelete(null); handleDelete(slot); }} onCancel={() => setAskDelete(null)} />
      <div className="box">
        <div className="box-title">NEW GAME</div>
        {namingNewGame && (
          <SaveNamePrompt busy={startingNewGame} onConfirm={startNamedGame}
            onCancel={() => { setNamingNewGame(false); setConfirmingNewGame(false); }} />
        )}
        {!confirmingNewGame ? (
          <button className="cta" onClick={() => setConfirmingNewGame(true)}>
            START NEW GAME
          </button>
        ) : (
          <>
            <p className="muted">This will end your current game. Make sure you've saved first.</p>
            <div className="cta-row">
              <button className="cta danger" onClick={handleNewGame} disabled={startingNewGame}>
                {startingNewGame ? 'STARTING...' : 'CONFIRM NEW GAME'}
              </button>
              <button className="cta secondary" onClick={() => setConfirmingNewGame(false)}>
                CANCEL
              </button>
            </div>
          </>
        )}
      </div>

      {hasActiveLeague && (
        <div className="box">
          <div className="box-title">SAVE CURRENT LEAGUE</div>
          {status?.active && (
            <p style={{ marginTop: 0 }}>
              {status.last_saved?.at
                ? <span className="muted">Last saved {formatTimestamp(status.last_saved.at)} to "{status.last_saved.slot_name}". </span>
                : <span className="muted">Not saved yet. </span>}
              {status.unsaved ? <span className="gold">You have unsaved progress.</span> : <span className="muted">Everything is saved.</span>}
              {status.unsaved && status.slot_name && (
                <> <button type="button" className="tcase-link" disabled={saving} onClick={() => handleSave(status.slot_name)}>Save to "{status.slot_name}"</button></>
              )}
            </p>
          )}
          <div className="search-row">
            <input
              type="text"
              placeholder="Save name (e.g. my_league)"
              value={saveName}
              onChange={(e) => setSaveName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
            />
            <button className="cta" onClick={() => handleSave()} disabled={saving || !saveName.trim()}>
              {saving ? 'SAVING...' : 'SAVE'}
            </button>
          </div>
          <ErrorBox error={saveError} />
          {saveSuccess && <p className="muted">Saved.</p>}
        </div>
      )}

      <div className="box">
        <div className="box-title">LOAD A SAVE</div>
        {loading && <Loading />}
        {error && <ErrorBox error={error} onRetry={refetch} />}
        <ErrorBox error={loadError} />
        {saves && saves.length === 0 && <EmptyState>No saves yet. Start a league and save it to see it here.</EmptyState>}
        {saves && saves.length > 0 && (
          <div className="table-scroll">
            <SortTable>
              <thead>
                <tr><th>Save Name</th><th>Year</th><th>Race</th><th>Last Saved</th><th></th></tr>
              </thead>
              <tbody>
                {saves.map((s) => (
                  <tr key={s.slot_name}>
                    <td>{s.slot_name}</td>
                    <td>{s.current_year}</td>
                    <td>{s.current_race}</td>
                    <td className="muted">{formatTimestamp(s.updated_at)}</td>
                    <td>
                      <div className="cta-row" style={{ margin: 0 }}>
                        <button
                          className="cta secondary"
                          onClick={() => askThenLoad(s.slot_name)}
                          disabled={loadingSlot === s.slot_name}
                        >
                          {loadingSlot === s.slot_name ? 'LOADING...' : 'LOAD'}
                        </button>
                        <button
                          className="cta secondary"
                          onClick={() => handleExport(s.slot_name)}
                          disabled={exportingSlot === s.slot_name}
                        >
                          {exportingSlot === s.slot_name ? 'EXPORTING...' : 'EXPORT'}
                        </button>
                        <button
                          className="cta danger"
                          onClick={() => setAskDelete(s.slot_name)}
                          disabled={deletingSlot === s.slot_name}
                        >
                          {deletingSlot === s.slot_name ? '...' : 'DELETE'}
                        </button>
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
        <div className="box-title">IMPORT A SAVE</div>
        <p className="muted">
          Saves live in this browser on this device. Use EXPORT above to keep a backup file or move a league
          to another device, then import that file here.
        </p>
        <input
          ref={importInput}
          type="file"
          style={{ display: 'none' }}
          onChange={handleImportFile}
        />
        <div className="cta-row">
          <button className="cta secondary" onClick={() => importInput.current?.click()} disabled={importing}>
            {importing ? 'IMPORTING...' : 'IMPORT SAVE FILE'}
          </button>
        </div>
        <ErrorBox error={importError} />
        {importDone && <p className="muted">Imported as "{importDone}". Load it from the list above.</p>}
      </div>
    </div>
  );
}
