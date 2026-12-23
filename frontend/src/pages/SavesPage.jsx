import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import SaveNamePrompt from '../components/SaveNamePrompt';
import SortTable from '../components/SortTable';

function formatTimestamp(iso) {
  try {
    const d = new Date(iso);
    return d.toLocaleString();
  } catch {
    return iso;
  }
}

export default function SavesPage() {
  const navigate = useNavigate();
  const { hasActiveLeague, loadLeague, startNewLeague } = useGame();
  const { data: saves, error, loading, refetch } = useApiData(() => api.listSaves(), []);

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

  const handleSave = async () => {
    if (!saveName.trim()) return;
    setSaving(true);
    setSaveError(null);
    setSaveSuccess(false);
    try {
      await api.saveGame(saveName.trim());
      setSaveSuccess(true);
      setSaveName('');
      refetch();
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
          <div className="search-row">
            <input
              type="text"
              placeholder="Save name (e.g. my_league)"
              value={saveName}
              onChange={(e) => setSaveName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
            />
            <button className="cta" onClick={handleSave} disabled={saving || !saveName.trim()}>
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
                          onClick={() => handleLoad(s.slot_name)}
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
                          onClick={() => handleDelete(s.slot_name)}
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
