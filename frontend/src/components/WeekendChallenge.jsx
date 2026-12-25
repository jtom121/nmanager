import React, { useEffect, useMemo, useRef, useState } from 'react';
import { api } from '../api/client';
import { ErrorBox } from './Common';

// One optional minigame a race weekend for a player with a team (NMBeta
// 0.0.4.7). Its result nudges this weekend's race and/or qualifying for the
// player's cars a little; skipping it changes nothing.

function effectLines(effects) {
  const out = [];
  const sign = (v) => (v > 0 ? 'better' : 'worse');
  if (effects.race) out.push(`Race pace: a little ${sign(effects.race)}`);
  if (effects.qual) out.push(`Qualifying: a little ${sign(effects.qual)}`);
  if (effects.pit) out.push(`Pit crew: ${effects.pit > 0 ? '+' : ''}${effects.pit} this weekend`);
  if (effects.crash && effects.crash !== 1) out.push(`Chance of getting caught in wrecks: ${effects.crash > 1 ? 'higher' : 'lower'}`);
  if (effects.speeding) out.push(`Risk of a pit road speeding penalty: ${Math.round(effects.speeding * 100)}%`);
  if (effects.rear) out.push('Starts at the rear (failed inspection)');
  if (effects.rival) out.push(`${effects.rival.driver}: ${effects.rival.race > 0 ? 'fired up' : effects.rival.race < 0 ? 'rattled' : 'in a feud with you'} this race`);
  if (effects.pit_cars) {
    Object.entries(effects.pit_cars).forEach(([car, v]) => out.push(`#${car} pit crew: ${v > 0 ? '+' : ''}${v} this weekend`));
  }
  if (effects.rain_setup) out.push(`${effects.rain_setup === 'wet' ? 'Wet' : 'Dry'} setup: decided by the weather on race day`);
  if (effects.reliability && effects.reliability !== 1) {
    out.push(`Engine failure risk: ${effects.reliability > 1 ? 'higher' : 'lower'} (x${effects.reliability})`);
  }
  return out;
}

const PIT_ORDER = ['JACK', 'RF', 'RR', 'LF', 'LR', 'DROP'];

function PitStopGame({ onSubmit, busy }) {
  const [started, setStarted] = useState(null);
  const [step, setStep] = useState(0);
  const [mistakes, setMistakes] = useState(0);
  const layout = useMemo(() => [...PIT_ORDER].sort(() => Math.random() - 0.5), [started]);
  const tap = (label) => {
    if (!started) return;
    if (label !== PIT_ORDER[step]) { setMistakes((m) => m + 1); return; }
    if (step + 1 === PIT_ORDER.length) {
      onSubmit({ seconds: (performance.now() - started) / 1000, mistakes });
      setStarted(null);
      return;
    }
    setStep(step + 1);
  };
  if (!started) {
    return (
      <div className="cta-row">
        <button className="cta" disabled={busy} onClick={() => { setStep(0); setMistakes(0); setStarted(performance.now()); }}>
          START THE STOP
        </button>
      </div>
    );
  }
  return (
    <div>
      <p className="muted" style={{ margin: '0.25rem 0' }}>
        Next: <b>{PIT_ORDER[step]}</b> &nbsp; (order: {PIT_ORDER.join(' → ')}){mistakes ? ` — ${mistakes} wrong` : ''}
      </p>
      <div className="minigame-grid">
        {layout.map((label) => (
          <button key={label} type="button" className={`opt-btn${PIT_ORDER.indexOf(label) < step ? ' active' : ''}`}
            onClick={() => tap(label)}>{label}</button>
        ))}
      </div>
    </div>
  );
}

function SetupGame({ view, onSubmit, busy }) {
  const [df, setDf] = useState(5);
  const [pr, setPr] = useState(5);
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <label className="minigame-slider">Downforce: <b>{df}</b>
        <input type="range" min="1" max="10" value={df} onChange={(e) => setDf(Number(e.target.value))} />
        <span className="muted">low drag ← → high grip</span>
      </label>
      <label className="minigame-slider">Tire pressure: <b>{pr}</b>
        <input type="range" min="1" max="10" value={pr} onChange={(e) => setPr(Number(e.target.value))} />
        <span className="muted">low ← → high</span>
      </label>
      <div className="cta-row"><button className="cta" disabled={busy} onClick={() => onSubmit({ downforce: df, pressure: pr })}>LOCK IN SETUP</button></div>
    </div>
  );
}

function EngineGame({ view, onAction, busy }) {
  const pushes = view.state?.pushes || 0;
  return (
    <div>
      <p style={{ margin: '0.25rem 0' }}>Pushes so far: <b>{pushes}</b> of 5</p>
      {(view.state?.log || []).length > 0 && <ul className="minigame-notes">{view.state.log.map((l) => <li key={l}>{l}</li>)}</ul>}
      <div className="cta-row">
        <button className="cta" disabled={busy} onClick={() => onAction('push')}>PUSH IT</button>
        <button className="cta secondary" disabled={busy} onClick={() => onAction('stop')}>{pushes ? 'STOP HERE' : 'LEAVE IT'}</button>
      </div>
    </div>
  );
}

function FuelGame({ view, onSubmit, busy }) {
  const [laps, setLaps] = useState('');
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <label>Laps per tank:{' '}
        <input type="number" min="1" max="200" value={laps} onChange={(e) => setLaps(e.target.value)} style={{ width: '6rem' }} />
      </label>
      <div className="cta-row"><button className="cta" disabled={busy || !laps} onClick={() => onSubmit({ laps: Number(laps) })}>MAKE THE CALL</button></div>
    </div>
  );
}

function ChoiceGame({ view, onSubmit, busy }) {
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <div className="cta-row">
        {(view.choices || []).map((c) => (
          <button key={c.key} className="cta secondary" disabled={busy} onClick={() => onSubmit({ choice: c.key })}>{c.label.toUpperCase()}</button>
        ))}
      </div>
    </div>
  );
}

function QualLapGame({ onSubmit, busy }) {
  const [corner, setCorner] = useState(-1);
  const [hits, setHits] = useState(0);
  const [pos, setPos] = useState(0);
  const zone = useMemo(() => {
    const width = 18 - corner * 3;
    const start = 15 + Math.random() * (70 - width);
    return { start, end: start + width };
  }, [corner]);
  const frame = useRef(null);
  useEffect(() => {
    if (corner < 0 || corner > 2) return undefined;
    const speed = 0.09 + corner * 0.03;
    const t0 = performance.now();
    const tick = (t) => {
      const x = ((t - t0) * speed) % 200;
      setPos(x > 100 ? 200 - x : x);
      frame.current = requestAnimationFrame(tick);
    };
    frame.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame.current);
  }, [corner]);
  const turnIn = () => {
    const hit = pos >= zone.start && pos <= zone.end;
    const total = hits + (hit ? 1 : 0);
    setHits(total);
    if (corner >= 2) { setCorner(3); onSubmit({ hits: total }); } else setCorner(corner + 1);
  };
  if (corner < 0) {
    return <div className="cta-row"><button className="cta" disabled={busy} onClick={() => { setHits(0); setCorner(0); }}>START THE LAP</button></div>;
  }
  return (
    <div>
      <p style={{ margin: '0.25rem 0' }}>Corner {Math.min(corner + 1, 3)} of 3 — clean so far: {hits}</p>
      <div className="minigame-track">
        <div className="minigame-zone" style={{ left: `${zone.start}%`, width: `${zone.end - zone.start}%` }} />
        <div className="minigame-needle" style={{ left: `${pos}%` }} />
      </div>
      <div className="cta-row"><button className="cta" disabled={busy || corner > 2} onClick={turnIn}>TURN IN</button></div>
    </div>
  );
}

function RestartGame({ onSubmit, busy }) {
  const [phase, setPhase] = useState('idle'); // idle, waiting, green
  const greenAt = useRef(0);
  const timer = useRef(null);
  useEffect(() => () => clearTimeout(timer.current), []);
  const begin = () => {
    setPhase('waiting');
    timer.current = setTimeout(() => { greenAt.current = performance.now(); setPhase('green'); }, 1500 + Math.random() * 2500);
  };
  const tap = () => {
    if (phase === 'waiting') { clearTimeout(timer.current); setPhase('idle'); onSubmit({ false_start: true }); return; }
    if (phase === 'green') { setPhase('idle'); onSubmit({ ms: Math.round(performance.now() - greenAt.current) }); }
  };
  if (phase === 'idle') return <div className="cta-row"><button className="cta" disabled={busy} onClick={begin}>LINE UP FOR THE RESTART</button></div>;
  return (
    <button type="button" className={`minigame-light ${phase}`} onClick={tap}>
      {phase === 'green' ? 'GREEN! GO!' : 'Wait for green...'}
    </button>
  );
}

const PIT_LIMIT = 55;

function PitSpeedGame({ onSubmit, busy }) {
  const [running, setRunning] = useState(false);
  const [mph, setMph] = useState(0);
  const frame = useRef(null);
  useEffect(() => {
    if (!running) return undefined;
    const t0 = performance.now();
    const tick = (t) => {
      // Climbs to ~70 mph over about 2.5 s, easing toward the top.
      const v = 70 * (1 - Math.exp(-(t - t0) / 1100));
      setMph(v);
      if (v < 69.5) frame.current = requestAnimationFrame(tick);
    };
    frame.current = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame.current);
  }, [running]);
  const hold = () => { cancelAnimationFrame(frame.current); setRunning(false); onSubmit({ mph, limit: PIT_LIMIT }); };
  if (!running) {
    return <div className="cta-row"><button className="cta" disabled={busy} onClick={() => { setMph(0); setRunning(true); }}>ENTER PIT ROAD</button></div>;
  }
  return (
    <div>
      <p style={{ margin: '0.25rem 0', fontSize: '1.6rem', fontWeight: 700 }}>{mph.toFixed(1)} mph <span className="muted" style={{ fontSize: '0.9rem' }}>limit {PIT_LIMIT}</span></p>
      <div className="minigame-track">
        <div className="minigame-zone" style={{ left: `${((PIT_LIMIT - 4) / 70) * 100}%`, width: `${(4 / 70) * 100}%` }} />
        <div className="minigame-needle" style={{ left: `${Math.min(100, (mph / 70) * 100)}%` }} />
      </div>
      <div className="cta-row"><button className="cta" onClick={hold}>HOLD IT HERE</button></div>
    </div>
  );
}

function SpotterGame({ view, onSubmit, busy }) {
  const [phase, setPhase] = useState('idle'); // idle, showing, answer
  const [shown, setShown] = useState(-1);
  const [said, setSaid] = useState([]);
  const calls = view.calls || [];
  useEffect(() => {
    if (phase !== 'showing') return undefined;
    if (shown >= calls.length) { setPhase('answer'); return undefined; }
    const t = setTimeout(() => setShown(shown + 1), shown < 0 ? 400 : 1100);
    return () => clearTimeout(t);
  }, [phase, shown, calls.length]);
  if (phase === 'idle') {
    return <div className="cta-row"><button className="cta" disabled={busy} onClick={() => { setShown(-1); setSaid([]); setPhase('showing'); }}>LISTEN TO THE SPOTTER</button></div>;
  }
  if (phase === 'showing') {
    return <div className="minigame-light waiting" style={{ cursor: 'default' }}>{shown >= 0 && shown < calls.length ? `"${calls[shown]}"` : '...'}</div>;
  }
  const add = (c) => {
    const next = [...said, c];
    setSaid(next);
    if (next.length >= calls.length) { setPhase('idle'); onSubmit({ calls: next }); }
  };
  return (
    <div>
      <p style={{ margin: '0.25rem 0' }}>Repeat the calls in order ({said.length}/{calls.length}): {said.join(' → ')}</p>
      <div className="minigame-grid">
        {(view.call_options || []).map((c) => <button key={c} type="button" className="opt-btn" disabled={busy} onClick={() => add(c)}>{c}</button>)}
      </div>
    </div>
  );
}

function WindTunnelGame({ view, onSubmit, busy }) {
  const [picked, setPicked] = useState([]);
  const toggle = (k) => setPicked((p) => (p.includes(k) ? p.filter((x) => x !== k) : p.length < 3 ? [...p, k] : p));
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <div className="minigame-grid" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
        {(view.tweaks || []).map((t) => (
          <button key={t.key} type="button" className={`opt-btn${picked.includes(t.key) ? ' active' : ''}`} onClick={() => toggle(t.key)}>{t.label}</button>
        ))}
      </div>
      <div className="cta-row"><button className="cta" disabled={busy || picked.length !== 3} onClick={() => onSubmit({ tweaks: picked })}>RUN THE TUNNEL ({picked.length}/3)</button></div>
    </div>
  );
}

function BrakeBiasGame({ view, onSubmit, busy }) {
  const [bias, setBias] = useState(5);
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <label className="minigame-slider">Brake bias: <b>{bias}</b>
        <input type="range" min="1" max="10" value={bias} onChange={(e) => setBias(Number(e.target.value))} />
        <span className="muted">rear ← → front</span>
      </label>
      <div className="cta-row"><button className="cta" disabled={busy} onClick={() => onSubmit({ bias })}>SET THE BIAS</button></div>
    </div>
  );
}

function LugNutGame({ onSubmit, busy }) {
  const [started, setStarted] = useState(null);
  const [count, setCount] = useState(0);
  const [misses, setMisses] = useState(0);
  const [lit, setLit] = useState(0);
  const next = () => setLit(Math.floor(Math.random() * 5));
  const tap = (i) => {
    if (!started) return;
    if (i !== lit) { setMisses((m) => m + 1); return; }
    if (count + 1 >= 20) {
      onSubmit({ seconds: (performance.now() - started) / 1000, misses });
      setStarted(null);
      return;
    }
    setCount(count + 1);
    next();
  };
  if (!started) {
    return <div className="cta-row"><button className="cta" disabled={busy} onClick={() => { setCount(0); setMisses(0); next(); setStarted(performance.now()); }}>START THE DRILL</button></div>;
  }
  return (
    <div>
      <p className="muted" style={{ margin: '0.25rem 0' }}>Wheel {Math.floor(count / 5) + 1} of 4 — nut {(count % 5) + 1} of 5{misses ? ` — ${misses} missed` : ''}</p>
      <div className="minigame-grid" style={{ gridTemplateColumns: 'repeat(5, 1fr)' }}>
        {[0, 1, 2, 3, 4].map((i) => (
          <button key={i} type="button" className={`opt-btn${i === lit ? ' active' : ''}`} onClick={() => tap(i)}>{i === lit ? '●' : '○'}</button>
        ))}
      </div>
    </div>
  );
}

function FuelPourGame({ onSubmit, busy }) {
  const [fill, setFill] = useState(0);
  const [pouring, setPouring] = useState(false);
  const frame = useRef(null);
  const level = useRef(0);
  useEffect(() => () => cancelAnimationFrame(frame.current), []);
  const start = () => {
    if (busy) return;
    setPouring(true);
    const t0 = performance.now() - (level.current / 110) * 2200;
    const tick = (t) => {
      const v = Math.min(115, ((t - t0) / 2200) * 110);
      level.current = v;
      setFill(v);
      if (v < 115) frame.current = requestAnimationFrame(tick);
    };
    frame.current = requestAnimationFrame(tick);
  };
  const stop = () => {
    if (!pouring) return;
    cancelAnimationFrame(frame.current);
    setPouring(false);
    onSubmit({ fill: level.current });
  };
  return (
    <div>
      <p style={{ margin: '0.25rem 0', fontSize: '1.4rem', fontWeight: 700 }}>{Math.round(fill)}%</p>
      <div className="minigame-track">
        <div className="minigame-zone" style={{ left: `${(93 / 115) * 100}%`, width: `${(7 / 115) * 100}%` }} />
        <div className="minigame-needle" style={{ left: `${Math.min(100, (fill / 115) * 100)}%` }} />
      </div>
      <div className="cta-row">
        <button className="cta" disabled={busy} style={{ touchAction: 'none', userSelect: 'none' }}
          onPointerDown={start} onPointerUp={stop} onPointerLeave={stop}>
          {pouring ? 'POURING… LET GO AT THE LINE' : 'HOLD TO POUR'}
        </button>
      </div>
    </div>
  );
}

function TireAllocGame({ view, onSubmit, busy }) {
  const [used, setUsed] = useState(3);
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <label className="minigame-slider">Sets for practice: <b>{used}</b> (race: {6 - used})
        <input type="range" min="0" max="6" value={used} onChange={(e) => setUsed(Number(e.target.value))} />
        <span className="muted">save for the race ← → better qualifying</span>
      </label>
      <div className="cta-row"><button className="cta" disabled={busy} onClick={() => onSubmit({ practice_sets: used })}>LOCK IN</button></div>
    </div>
  );
}

function PracticePlanGame({ view, onSubmit, busy }) {
  const [q, setQ] = useState(50);
  return (
    <div>
      <ul className="minigame-notes">{(view.notes || []).map((n) => <li key={n}>{n}</li>)}</ul>
      <label className="minigame-slider">Qualifying runs: <b>{q}%</b> · Race runs: <b>{100 - q}%</b>
        <input type="range" min="0" max="100" step="10" value={q} onChange={(e) => setQ(Number(e.target.value))} />
        <span className="muted">race runs ← → qualifying runs</span>
      </label>
      <div className="cta-row"><button className="cta" disabled={busy} onClick={() => onSubmit({ qual_share: q })}>SET THE PLAN</button></div>
    </div>
  );
}

function TrackWalkGame({ view, onSubmit, busy }) {
  const [cols, rows] = view.grid || [5, 4];
  const bumps = view.bumps || [];
  const [steps, setSteps] = useState([]);
  const found = steps.filter((i) => bumps.includes(i)).length;
  const near = (i) => bumps.some((b) => Math.abs((b % cols) - (i % cols)) <= 1 && Math.abs(Math.floor(b / cols) - Math.floor(i / cols)) <= 1);
  const tap = (i) => {
    if (steps.includes(i) || busy) return;
    const next = [...steps, i];
    setSteps(next);
    const f = next.filter((x) => bumps.includes(x)).length;
    if (next.length >= (view.steps || 6) || f >= bumps.length) setTimeout(() => onSubmit({ steps: next }), 500);
  };
  return (
    <div>
      <p className="muted" style={{ margin: '0.25rem 0' }}>
        Steps left: {(view.steps || 6) - steps.length} — bumps found: {found} of {bumps.length}. A miss tells you if a bump is close (warm) or not (cold).
      </p>
      <div className="minigame-grid" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
        {Array.from({ length: cols * rows }, (_, i) => {
          const done = steps.includes(i);
          const label = !done ? '' : bumps.includes(i) ? 'BUMP' : near(i) ? 'warm' : 'cold';
          return <button key={i} type="button" className={`opt-btn${done && bumps.includes(i) ? ' active' : ''}`} onClick={() => tap(i)}>{label || '·'}</button>;
        })}
      </div>
    </div>
  );
}

export default function WeekendChallenge({ weekKey, raceOver = false }) {
  const [view, setView] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    let live = true;
    api.minigame().then((r) => { if (live) setView(r.minigame); }).catch(() => {});
    return () => { live = false; };
  }, [weekKey]);
  if (!view || (raceOver && !view.done)) return null;   // (too late to help once the race is run)
  // From the engine itself, so it's never a stale page value.
  const qualifyingDone = !!view.qualifying_done;
  const send = async (data) => {
    setBusy(true); setError(null);
    try { setView((await api.playMinigame(data)).minigame); } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const submit = (data) => send({ action: 'play', ...data });
  const action = (a) => send({ action: a });
  const games = {
    pit_stop: <PitStopGame onSubmit={submit} busy={busy} />,
    setup: <SetupGame view={view} onSubmit={submit} busy={busy} />,
    engine: <EngineGame view={view} onAction={action} busy={busy} />,
    fuel: <FuelGame view={view} onSubmit={submit} busy={busy} />,
    pit_speed: <PitSpeedGame onSubmit={submit} busy={busy} />,
    spotter: <SpotterGame view={view} onSubmit={submit} busy={busy} />,
    wind_tunnel: <WindTunnelGame view={view} onSubmit={submit} busy={busy} />,
    brake_bias: <BrakeBiasGame view={view} onSubmit={submit} busy={busy} />,
    qual_lap: <QualLapGame onSubmit={submit} busy={busy} />,
    restart: <RestartGame onSubmit={submit} busy={busy} />,
    lug_nuts: <LugNutGame onSubmit={submit} busy={busy} />,
    fuel_pour: <FuelPourGame onSubmit={submit} busy={busy} />,
    tire_alloc: <TireAllocGame view={view} onSubmit={submit} busy={busy} />,
    practice_plan: <PracticePlanGame view={view} onSubmit={submit} busy={busy} />,
    track_walk: <TrackWalkGame view={view} onSubmit={submit} busy={busy} />,
  };
  return (
    <div className="box">
      <div className="box-title">WEEKEND CHALLENGE — {view.title.toUpperCase()}</div>
      {view.done ? (
        <>
          <p style={{ marginTop: 0 }}>{view.result}</p>
          {effectLines(view.effects).length > 0 && (
            <ul className="minigame-notes">{effectLines(view.effects).map((l) => <li key={l}>{l}</li>)}</ul>
          )}
          {qualifyingDone && view.effects?.qual ? <p className="muted">Qualifying had already run, so that part doesn't count this week.</p> : null}
        </>
      ) : !open ? (
        <>
          <p className="muted" style={{ marginTop: 0 }}>Optional: {view.about}</p>
          <div className="cta-row">
            <button className="cta" onClick={() => setOpen(true)}>PLAY</button>
            <button className="cta secondary" disabled={busy} onClick={() => action('skip')}>SKIP</button>
          </div>
        </>
      ) : (
        <>
          <p className="muted" style={{ marginTop: 0 }}>{view.about}</p>
          {qualifyingDone && ['qual_lap', 'track_walk'].includes(view.game) && (
            <p className="muted">Qualifying has already run, so this one won't count this week.</p>
          )}
          {games[view.game] || (view.choices ? <ChoiceGame view={view} onSubmit={submit} busy={busy} /> : null)}
        </>
      )}
      <ErrorBox error={error} />
    </div>
  );
}
