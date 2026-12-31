import { isConfirmSkipped } from '../components/ConfirmDialog';
import { NEXT_WEEKEND_SKIP } from './RaceWeekendPage';
import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import { ErrorBox } from '../components/Common';
import { useGame } from '../GameContext';
import OwnerNotice from '../components/OwnerNotice';
import LeagueEvolution from '../components/LeagueEvolution';
import { getSettings, saveSettings, resetSetting, TEXT_SIZES, BG_COLORS, TEXT_COLORS, HEADING_COLORS, HEADING_FONTS, TEXT_FONTS } from '../settings';

function ExportLeaguePanel() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const handleExport = async () => {
    setBusy(true);
    setError(null);
    try {
      const bundle = await api.leagueExport();
      const blob = new Blob([JSON.stringify(bundle, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `nmanager-custom-league-${Date.now()}.json`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="box">
      <div className="box-title">SHARE THIS LEAGUE</div>
      <p className="muted">
        Export this league's current teams, drivers, schedule, and points/Chase rules as a file a
        friend can import on the Customize League screen to start their own league with the same setup.
      </p>
      <ErrorBox error={error} />
      <div className="cta-row">
        <button className="cta secondary" onClick={handleExport} disabled={busy}>{busy ? 'EXPORTING...' : 'EXPORT LEAGUE'}</button>
      </div>
    </div>
  );
}

function NextWeekendPanel() {
  const [ask, setAsk] = useState(!isConfirmSkipped(NEXT_WEEKEND_SKIP));
  const choose = (value) => {
    try { if (value) localStorage.removeItem(NEXT_WEEKEND_SKIP); else localStorage.setItem(NEXT_WEEKEND_SKIP, 'true'); } catch { /* ignore */ }
    setAsk(value);
  };
  return (
    <div className="box">
      <div className="section-heading">ASK BEFORE SIMULATING RACES</div>
      <p className="muted" style={{ marginTop: 0 }}>
        NEXT WEEKEND asks first when this weekend still has races you haven't run.
      </p>
      <div className="cta-row">
        <button className={ask ? 'nav-btn active' : 'nav-btn'} onClick={() => choose(true)}>On</button>
        <button className={!ask ? 'nav-btn active' : 'nav-btn'} onClick={() => choose(false)}>Off</button>
      </div>
    </div>
  );
}
function WatchRacesPanel() {
  const [enabled, setEnabled] = useState(!!getSettings().watchRaces);
  const choose = (value) => { saveSettings({ watchRaces: value }); setEnabled(value); };
  return (
    <div className="box">
      <div className="section-heading">WATCH RACES</div>
      <p className="muted" style={{ marginTop: 0 }}>
        When you run a race, its Race Events open right away and play out one event at a time, like
        watching the race. Pause, fast-forward or skip to the end at any time.
      </p>
      <div className="cta-row">
        <button className={enabled ? 'nav-btn active' : 'nav-btn'} onClick={() => choose(true)}>On</button>
        <button className={!enabled ? 'nav-btn active' : 'nav-btn'} onClick={() => choose(false)}>Off</button>
      </div>
    </div>
  );
}

function DisplayCountryPanel() {
  const [enabled, setEnabled] = useState(!!getSettings().displayCountry);
  const choose = (value) => { saveSettings({ displayCountry: value }); setEnabled(value); };
  return (
    <div className="box">
      <div className="section-heading">DISPLAY COUNTRY</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Shows each driver's country flag to the right of their name in standings, results, rosters and elsewhere.
      </p>
      <div className="cta-row">
        <button className={enabled ? 'nav-btn active' : 'nav-btn'} onClick={() => choose(true)}>On</button>
        <button className={!enabled ? 'nav-btn active' : 'nav-btn'} onClick={() => choose(false)}>Off</button>
      </div>
    </div>
  );
}

function TradingCardsPanel() {
  const { refreshMenuState } = useGame();
  const [settings, setSettings] = useState(null);
  const [error, setError] = useState(null);
  useEffect(() => { api.appSettings().then(setSettings).catch(setError); }, []);
  const choose = async (value) => {
    setError(null);
    try {
      setSettings(await api.updateAppSettings({ trading_cards: value }));
      refreshMenuState().catch(() => {});
    } catch (err) {
      setError(err);
    }
  };
  const on = settings?.trading_cards !== false;
  return (
    <div className="box">
      <div className="section-heading">TRADING CARDS</div>
      <p className="muted" style={{ marginTop: 0 }}>
        A pack of cards after every race, to open and collect in the Trophy Case. It's just for fun and has no effect on
        the racing. Turning it off stops new packs and hides the cards; you keep the ones you have.
      </p>
      <ErrorBox error={error} />
      <div className="cta-row">
        <button className={settings && on ? 'nav-btn active' : 'nav-btn'} disabled={!settings} onClick={() => choose(true)}>On</button>
        <button className={settings && !on ? 'nav-btn active' : 'nav-btn'} disabled={!settings} onClick={() => choose(false)}>Off</button>
      </div>
    </div>
  );
}

const REPLAY_CHOICES = [[0, 'All seasons'], [25, 'Last 25'], [10, 'Last 10'], [5, 'Last 5']];

function ReplayMemoryPanel() {
  const [settings, setSettings] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.appSettings().then(setSettings).catch(setError);
  }, []);

  const choose = async (value) => {
    const current = settings?.replay_keep_seasons || 0;
    if (value === current) return;
    if (value && (!current || value < current)
        && !window.confirm(`Delete the Race Events replays of every non-Cup race more than ${value} seasons old? This can't be undone, and it applies to any league you play on this device.`)) return;
    setBusy(true);
    setError(null);
    try {
      setSettings(await api.updateAppSettings({ replay_keep_seasons: value }));
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const keep = settings?.replay_keep_seasons || 0;
  return (
    <div className="box">
      <div className="section-heading">MEMORY</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Very long leagues with every series turned on can run out of memory on phones. This deletes the lap-by-lap
        Race Events replays of older races outside the Cup Series (lower, international and custom series) —
        roughly a tenth of a 50-season league’s memory. Their results, standings, stats and NASCAR Classics
        entries stay; only the replay goes, permanently. Cup Series and exhibition replays are always kept.
      </p>
      <ErrorBox error={error} />
      <div className="cta-row">
        {REPLAY_CHOICES.map(([value, label]) => (
          <button key={value} className={keep === value ? 'nav-btn active' : 'nav-btn'} disabled={busy || !settings}
            onClick={() => choose(value)}>{label}</button>
        ))}
      </div>
      {settings && (
        <p className="muted" style={{ fontSize: '0.9rem', marginBottom: 0 }}>
          {keep
            ? `Currently: replays are kept for the last ${keep} seasons; older ones are deleted as seasons finish.`
            : 'Currently: every replay is kept.'}
        </p>
      )}
    </div>
  );
}

function AutosavePanel() {
  const [settings, setSettings] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.appSettings().then(setSettings).catch(setError);
  }, []);

  const toggle = async (enabled) => {
    setBusy(true);
    setError(null);
    try {
      setSettings(await api.updateAppSettings({ autosave_enabled: enabled }));
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const enabled = !!settings?.autosave_enabled;
  return (
    <div className="box">
      <div className="section-heading">AUTOSAVE</div>
      <p className="muted" style={{ marginTop: 0 }}>
        Automatically saves the game after every completed season. Skip Ahead saves once, when it finishes.
        Autosaves go to their own slot (your save name plus “(Autosave)”, or “Autosave” for a league you
        haven’t saved yet), so your manual saves are never overwritten. Load them from the Saves page.
      </p>
      <ErrorBox error={error} />
      <div className="cta-row">
        <button className={enabled ? 'nav-btn active' : 'nav-btn'} disabled={busy || !settings} onClick={() => toggle(true)}>On</button>
        <button className={!enabled ? 'nav-btn active' : 'nav-btn'} disabled={busy || !settings} onClick={() => toggle(false)}>Off</button>
      </div>
      {settings && (
        <p className="muted" style={{ fontSize: '0.9rem', marginBottom: 0 }}>
          {enabled
            ? `Currently: On${settings.autosave_slot_name ? `. This league autosaves to “${settings.autosave_slot_name}”.` : '.'}`
            : 'Currently: Off. The game is only saved when you save it.'}
        </p>
      )}
    </div>
  );
}

/** A color choice: preset buttons with a swatch, a custom picker, reset. */
function ColorSetting({ title, blurb, presets, defaultKey, value, onChoose, onReset }) {
  const active = value || defaultKey;
  const isCustom = active.startsWith('#');
  return (
    <div className="box">
      <div className="section-heading">{title}</div>
      <p className="muted" style={{ marginTop: 0 }}>{blurb}</p>
      <div className="cta-row" style={{ alignItems: 'center' }}>
        {Object.entries(presets).map(([key, { label, hex }]) => (
          <button
            key={key}
            className={!isCustom && active === key ? 'nav-btn active' : 'nav-btn'}
            onClick={() => onChoose(key)}
            style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}
          >
            <span aria-hidden="true" style={{ display: 'inline-block', width: '0.9rem', height: '0.9rem', borderRadius: '50%', background: hex, border: '1px solid rgba(255,255,255,0.35)' }} />
            {label}
          </button>
        ))}
        <label className={isCustom ? 'nav-btn active' : 'nav-btn'} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}>
          Custom
          <input
            type="color"
            value={isCustom ? active : presets[defaultKey].hex}
            onChange={(e) => onChoose(e.target.value)}
            style={{ width: '1.5rem', height: '1.5rem', padding: 0, border: 'none', background: 'none', cursor: 'pointer' }}
          />
        </label>
      </div>
      <p className="muted" style={{ fontSize: '0.9rem', marginBottom: 0 }}>
        Currently: {isCustom ? `Custom (${active})` : presets[active]?.label}
        {active !== defaultKey && (
          <> &middot; <button onClick={onReset} style={{ font: 'inherit', color: 'var(--gold)', background: 'none', border: 'none', padding: 0, cursor: 'pointer', textDecoration: 'underline' }}>Reset to {presets[defaultKey].label}</button></>
        )}
      </p>
    </div>
  );
}

/** A font choice, each button in its own font. */
function FontSetting({ title, blurb, fonts, value, heading, onChoose, onReset }) {
  const [first] = Object.keys(fonts);
  const active = fonts[value] ? value : first;
  return (
    <div className="box">
      <div className="section-heading">{title}</div>
      <p className="muted" style={{ marginTop: 0 }}>{blurb}</p>
      <div className="cta-row font-choices">
        {Object.entries(fonts).map(([key, { label, family }]) => (
          <button key={key} className={active === key ? 'nav-btn active' : 'nav-btn'} aria-pressed={active === key} style={{ fontFamily: `${family}, sans-serif`, fontWeight: heading ? 700 : 500 }}
            onClick={() => (key === first ? onReset() : onChoose(key))}>{label}</button>
        ))}
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const [settings, setSettings] = useState(getSettings());
  const activeSize = settings.textSize || 'auto';
  const activeBg = settings.bgColor || 'charcoal';
  const isCustomBg = activeBg.startsWith('#');

  const choose = (key) => {
    const updated = saveSettings({ textSize: key });
    setSettings(updated);
  };

  const useAutomaticTextSize = () => {
    const updated = resetSetting('textSize');
    setSettings(updated);
  };

  const chooseBg = (key) => {
    const updated = saveSettings({ bgColor: key });
    setSettings(updated);
  };

  const chooseCustomBg = (hex) => {
    const updated = saveSettings({ bgColor: hex });
    setSettings(updated);
  };

  const resetBg = () => {
    const updated = resetSetting('bgColor');
    setSettings(updated);
  };

  return (
    <div>
      <div className="box">
        <div className="box-title">SETTINGS</div>

        <div className="section-heading">TEXT SIZE</div>
        <p className="muted" style={{ marginTop: 0 }}>
          Everything in the app scales with this, not just text — buttons, tables, spacing.
          On a phone this defaults to Compact automatically; pick a size below to override that.
        </p>
        <div className="cta-row">
          {Object.entries(TEXT_SIZES).map(([key, { label }]) => (
            <button
              key={key}
              className={activeSize === key ? 'nav-btn active' : 'nav-btn'}
              onClick={() => choose(key)}
            >
              {label}
            </button>
          ))}
          <button
            className={activeSize === 'auto' ? 'nav-btn active' : 'nav-btn'}
            onClick={useAutomaticTextSize}
          >
            Automatic
          </button>
        </div>
        <p className="muted" style={{ fontSize: '0.9rem', marginBottom: 0 }}>
          {activeSize === 'auto'
            ? 'Currently: Automatic — Compact on phone-sized screens, Normal otherwise.'
            : `Currently: ${TEXT_SIZES[activeSize]?.label} — ${TEXT_SIZES[activeSize]?.hint}`}
        </p>
      </div>

      <div className="box">
        <div className="section-heading">BACKGROUND COLOR</div>
        <p className="muted" style={{ marginTop: 0 }}>
          Recolors the whole app — frame, boxes, and buttons — around whichever color you
          pick. Text and headings keep their own colors (they can be changed below).
        </p>
        <div className="cta-row" style={{ alignItems: 'center' }}>
          {Object.entries(BG_COLORS).map(([key, { label, base }]) => (
            <button
              key={key}
              className={!isCustomBg && activeBg === key ? 'nav-btn active' : 'nav-btn'}
              onClick={() => chooseBg(key)}
              style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}
            >
              <span
                aria-hidden="true"
                style={{
                  display: 'inline-block',
                  width: '0.9rem',
                  height: '0.9rem',
                  borderRadius: '50%',
                  background: base,
                  border: '1px solid rgba(255,255,255,0.35)',
                }}
              />
              {label}
            </button>
          ))}
          <label
            className={isCustomBg ? 'nav-btn active' : 'nav-btn'}
            style={{ display: 'inline-flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
          >
            Custom
            <input
              type="color"
              value={isCustomBg ? activeBg : '#262b4a'}
              onChange={(e) => chooseCustomBg(e.target.value)}
              style={{ width: '1.5rem', height: '1.5rem', padding: 0, border: 'none', background: 'none', cursor: 'pointer' }}
            />
          </label>
        </div>
        <p className="muted" style={{ fontSize: '0.9rem', marginBottom: 0 }}>
          Currently: {isCustomBg ? `Custom (${activeBg})` : BG_COLORS[activeBg]?.label}
          {activeBg !== 'charcoal' && (
            <> &middot; <button onClick={resetBg} style={{ font: 'inherit', color: 'var(--gold)', background: 'none', border: 'none', padding: 0, cursor: 'pointer', textDecoration: 'underline' }}>Reset to Charcoal</button></>
          )}
        </p>
      </div>

      <ColorSetting
        title="TEXT COLOR"
        blurb="The color of regular text throughout the app."
        presets={TEXT_COLORS}
        defaultKey="white"
        value={settings.textColor}
        onChoose={(v) => setSettings(saveSettings({ textColor: v }))}
        onReset={() => setSettings(resetSetting('textColor'))}
      />

      <ColorSetting
        title="HEADING COLOR"
        blurb="The color of headings and the accents that go with them: box titles, the page header, buttons, links, star ratings and other highlights."
        presets={HEADING_COLORS}
        defaultKey="gold"
        value={settings.headingColor}
        onChoose={(v) => setSettings(saveSettings({ headingColor: v }))}
        onReset={() => setSettings(resetSetting('headingColor'))}
      />

      <FontSetting title="HEADING FONT" blurb="Titles, headings and the big numbers. Trading cards keep their own fonts." heading fonts={HEADING_FONTS} value={settings.headingFont}
        onChoose={(v) => setSettings(saveSettings({ headingFont: v }))} onReset={() => setSettings(resetSetting('headingFont'))} />
      <FontSetting title="TEXT FONT" blurb="Everything else: tables, stories, buttons." fonts={TEXT_FONTS} value={settings.textFont}
        onChoose={(v) => setSettings(saveSettings({ textFont: v }))} onReset={() => setSettings(resetSetting('textFont'))} />

      <div className="box">
        <div className="box-title">ABOUT THESE SETTINGS</div>
        <p className="muted" style={{ marginTop: 0, marginBottom: 0 }}>
          Text size, colors and fonts are saved on this device only (not part of your league save),
          so your phone and computer can each use whatever looks best on their own screen. Autosave
          is a game setting, so it applies wherever you play.
        </p>
      </div>

      <LeagueEvolution />

      <WatchRacesPanel />
      <NextWeekendPanel />
      <DisplayCountryPanel />
      <AutosavePanel />
      <TradingCardsPanel />
      <ReplayMemoryPanel />

      <ExportLeaguePanel />
      <p className="muted" style={{ fontSize: '0.85rem' }}>
        Track outlines are drawn from map data © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>, available under the Open Database License.
      </p>
      <OwnerNotice />
    </div>
  );
}
