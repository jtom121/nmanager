import React, { useState, useEffect } from 'react';
import { api } from '../api/client';
import { Loading, ErrorBox, OpenCarDot } from '../components/Common';
import { DriverNameLink } from '../components/DriverCardModal';
import { TeamNameLink } from '../components/TeamCardModal';
import { compareCarNumbers } from '../format';
import NumberBadge from '../components/NumberBadge';
import RaceResultSummary, { RaceEventsModal } from '../components/RaceResultSummary';
import { RaceResultsView, EntryListView, QualifyingWatch, MultiEventCard } from './RaceWeekendPage';
import { getSettings } from '../settings';
import SortTable from '../components/SortTable';

// Speedweeks on the Race Weekend page (NMBeta 0.0.8.5): the Cup card has a
// row per event -- The Clash, the Duels (with Daytona 500 qualifying), the
// Daytona 500 -- and the picked step's panel under them. Each step's backend
// call cascades through anything earlier that hasn't run yet, and calling a
// finished step again just shows its result.

function TransferTag({ row }) {
  // Chartered cars (and whoever already owns the front-row spot) never
  // show a tag here -- only open cars show whether they transferred in.
  if (row.transfer_status === 'transferred') return <span className="tag win">TRANSFERRED</span>;
  if (row.transfer_status === 'speed') return <span className="tag">IN ON SPEED</span>;
  if (row.transfer_status === 'guaranteed') return <span className="tag">GUARANTEED</span>;
  if (row.transfer_status === 'dnq') return <span className="tag dnq">DNQ</span>;
  return null;
}

function Winner({ label, w, openDriver }) {
  if (!w) return null;
  return (
    <>
      {label}
      <NumberBadge number={w.number} colors={w.number_colors} driverName={w.driver} size="sm" />
      <DriverNameLink name={w.driver} onOpen={openDriver} />
    </>
  );
}

export function SpeedweeksCupCard({ card, open, setOpen, onChanged, pageBusy, openDriver, openTeam, extra }) {
  const [status, setStatus] = useState(null);
  const [active, setActive] = useState(null);
  const [panelData, setPanelData] = useState({});
  const [busy, setBusy] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [eventsView, setEventsView] = useState(null);
  // Watch Races: races still to play after the one showing (Duel 2 after Duel 1).
  const [watchQueue, setWatchQueue] = useState([]);
  const [watchingQualifying, setWatchingQualifying] = useState(false);
  const [raceView, setRaceView] = useState(null); // {result, fresh, full}

  const loadStatus = () => api.speedweeksStatus().then(setStatus).catch(() => {});
  useEffect(() => { loadStatus(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const raceDone = !!card.race_done;
  const clashDone = !!status?.clash_done;
  const qualDone = !!status?.qualifying_done;
  const duelsDone = !!(status?.duel1_done && status?.duel2_done);

  const runStep = async (key) => {
    setBusy(key);
    setActionError(null);
    setOpen(true);
    try {
      let data;
      switch (key) {
        case 'clash_field': data = await api.speedweeksClashField(); break;
        case 'clash':
          data = await api.speedweeksRunClash();
          if (!clashDone && getSettings().watchRaces && (data.race_events || []).length) {
            setEventsView({ title: 'THE CLASH', events: data.race_events, rows: data.results, laps: data.laps });
          }
          break;
        case 'entry_list': data = await api.raceWeekendEntryList(); break;
        case 'qualifying':
          data = await api.speedweeksRunQualifying();
          setWatchingQualifying(!qualDone && !!getSettings().watchRaces && (data.qualifying_run || []).length > 0);
          break;
        case 'duels': {
          const [d1, d2] = await Promise.all([api.speedweeksRunDuel1(), api.speedweeksRunDuel2()]);
          data = { duel1: d1, duel2: d2 };
          if (!duelsDone && getSettings().watchRaces) {
            const views = [
              { title: 'DUEL 1', events: d1.race_events, rows: d1.results, laps: d1.laps },
              { title: 'DUEL 2', events: d2.race_events, rows: d2.results, laps: d2.laps },
            ].filter((v) => (v.events || []).length);
            if (views.length) { setEventsView(views[0]); setWatchQueue(views.slice(1)); }
          }
          break;
        }
        case 'starting_lineup': data = await api.speedweeksStartingLineup(); break;
        case 'race': {
          const res = await api.speedweeksRunRace(true);
          setRaceView({ result: res, fresh: !raceDone, full: false });
          break;
        }
        default: return;
      }
      if (data) setPanelData((prev) => ({ ...prev, [key]: data }));
      setActive(key);
      if (key !== 'clash_field' && key !== 'entry_list') {
        loadStatus();
        onChanged(key === 'race' && !raceDone);
      }
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(null);
    }
  };

  const toggle = (value) => {
    setOpen(value);
    if (value && !active) {
      // Opens on where the weekend is.
      const clashOn = status?.clash_enabled !== false;
      runStep(raceDone ? 'race' : duelsDone ? 'starting_lineup' : qualDone ? 'qualifying' : !clashOn ? 'entry_list' : clashDone ? 'clash' : 'clash_field');
    }
  };

  const allEvents = [
    { key: 'clash', title: 'THE CLASH',
      sub: clashDone ? <Winner label="Winner:" w={status?.clash_winner} openDriver={openDriver} /> : 'Non-points exhibition',
      buttons: [
        { key: 'clash_field', label: 'ENTRY LIST' },
        { key: 'clash', label: clashDone ? 'RESULTS' : 'RUN THE CLASH', primary: clashDone },
      ] },
    { key: 'duels', title: 'THE DUELS',
      sub: duelsDone && (status?.duel_winners || []).length
        ? status.duel_winners.map((w, i) => <Winner key={w.driver} label={i ? ' · ' : 'Winners:'} w={w} openDriver={openDriver} />)
        : 'Qualifying sets the front row, the Duels the rest',
      buttons: [
        { key: 'entry_list', label: 'ENTRY LIST' },
        { key: 'qualifying', label: 'QUALIFYING', primary: qualDone },
        { key: 'duels', label: duelsDone ? 'RESULTS' : 'RUN DUELS', primary: duelsDone },
      ] },
    { key: 'race', title: String(card.race_name || 'DAYTONA 500').toUpperCase(),
      sub: raceDone && card.winner ? <Winner label="Race Winner:" w={card.winner} openDriver={openDriver} /> : `${card.laps} laps, ${card.miles} miles`,
      buttons: [
        { key: 'starting_lineup', label: 'LINEUP', primary: duelsDone },
        { key: 'race', label: raceDone ? 'RESULTS' : 'RUN RACE', primary: raceDone },
      ] },
  ];
  // The Clash can be turned off in Commissioner.
  const events = allEvents.filter((ev) => ev.key !== "clash" || status?.clash_enabled !== false);

  return (
    <MultiEventCard title="CUP SERIES - SPEEDWEEKS" subs={[`Race ${card.race_number} of ${card.races_total}`]}
      events={events} open={open} setOpen={toggle} onButton={runStep} busy={busy || pageBusy} extra={extra}>
      <ErrorBox error={actionError} />
      {busy && <Loading label="WORKING..." />}
      {active === 'race' && raceView && !busy && (raceView.full
        ? <RaceResultSummary raceIndex={raceView.result.race_index} defaultShowFull onClose={() => setRaceView({ ...raceView, full: false, fresh: false })} />
        : <RaceResultsView result={raceView.result} onViewFullResults={() => setRaceView({ ...raceView, full: true, fresh: false })}
            openDriver={openDriver} openTeam={openTeam} autoWatch={raceView.fresh} />)}
      {active === 'clash_field' && panelData.clash_field && (
        <div className="box">
          <div className="box-title">THE CLASH — ENTRY LIST</div>
          <p className="muted" style={{ marginTop: 0 }}>
            {panelData.clash_field.entries.length} cars entered
          </p>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>#</th><th>Driver</th><th>Team</th></tr></thead>
              <tbody>
                {[...panelData.clash_field.entries].sort((a, b) => compareCarNumbers(a.number, b.number)).map((e) => (
                  <tr key={e.driver}>
                    <td><NumberBadge number={e.number} colors={e.number_colors} driverName={e.driver} size="sm" /></td>
                    <td><DriverNameLink name={e.driver} onOpen={openDriver} /></td>
                    <td><TeamNameLink name={e.team} onOpen={openTeam} /></td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}

      {active === 'clash' && panelData.clash && (
        <div className="box">
          <div className="box-title">THE CLASH — RESULTS</div>
          <p className="muted" style={{ marginTop: 0 }}>Non-points exhibition</p>
          {(panelData.clash.race_events || []).length > 0 && (
            <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.875rem' }}>
              <button className="cta secondary" onClick={() => setEventsView({ title: 'THE CLASH', events: panelData.clash.race_events, rows: panelData.clash.results, laps: panelData.clash.laps })}>RACE EVENTS</button>
            </div>
          )}
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th></th></tr></thead>
              <tbody>
                {panelData.clash.results.map((r) => (
                  <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                    <td className="pos-num">{r.position}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                    <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                    <td>{r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}

      {active === 'entry_list' && panelData.entry_list && (
        <EntryListView data={panelData.entry_list} openDriver={openDriver} openTeam={openTeam} cupTitle="Daytona 500" />
      )}

      {active === 'qualifying' && panelData.qualifying && watchingQualifying && (
        <QualifyingWatch title="DAYTONA 500" run={panelData.qualifying.qualifying_run}
          onDone={() => setWatchingQualifying(false)} openDriver={openDriver} doneLabel="FULL ORDER" />
      )}
      {active === 'qualifying' && panelData.qualifying && !watchingQualifying && (
        <div className="box">
          <div className="box-title">DAYTONA 500 QUALIFYING — FULL ORDER</div>
          {panelData.qualifying.rule && <p className="muted" style={{ marginTop: 0 }}>{panelData.qualifying.rule}</p>}
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th><th>Duel</th></tr></thead>
              <tbody>
                {panelData.qualifying.qualifying_order.map((r) => (
                  <tr key={r.driver} className={r.locked === 'front_row' ? 'lead-row' : ''}>
                    <td className="pos-num">{r.rank}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td><DriverNameLink name={r.driver} onOpen={openDriver} /><OpenCarDot row={r} />{r.locked === 'speed' && <> <span className="tag">IN</span></>}</td>
                    <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                    <td>{r.duel}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}

      {active === 'duels' && panelData.duels && (
        <div className="box">
          <div className="box-title">THE DUELS — RESULTS</div>
          <div className="grid-2-even">
            <div>
              <div className="section-heading">DUEL 1 (inside lane)</div>
              {(panelData.duels.duel1.race_events || []).length > 0 && (
                <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.5rem' }}>
                  <button className="cta secondary" onClick={() => setEventsView({ title: 'DUEL 1', events: panelData.duels.duel1.race_events, rows: panelData.duels.duel1.results, laps: panelData.duels.duel1.laps })}>RACE EVENTS</button>
                </div>
              )}
              <div className="table-scroll">
                <SortTable>
                  <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Pts</th><th></th></tr></thead>
                  <tbody>
                    {panelData.duels.duel1.results.map((r) => (
                      <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                        <td className="pos-num">{r.position}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                        <td>{r.duel_points || ''}</td>
                        <td>{r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>} <TransferTag row={r} /></td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
            <div>
              <div className="section-heading">DUEL 2 (outside lane)</div>
              {(panelData.duels.duel2.race_events || []).length > 0 && (
                <div className="cta-row" style={{ marginTop: 0, marginBottom: '0.5rem' }}>
                  <button className="cta secondary" onClick={() => setEventsView({ title: 'DUEL 2', events: panelData.duels.duel2.race_events, rows: panelData.duels.duel2.results, laps: panelData.duels.duel2.laps })}>RACE EVENTS</button>
                </div>
              )}
              <div className="table-scroll">
                <SortTable>
                  <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Pts</th><th></th></tr></thead>
                  <tbody>
                    {panelData.duels.duel2.results.map((r) => (
                      <tr key={r.driver} className={r.position === 1 ? 'lead-row' : ''}>
                        <td className="pos-num">{r.position}</td>
                        <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                        <td><DriverNameLink name={r.driver} onOpen={openDriver} /></td>
                        <td>{r.duel_points || ''}</td>
                        <td>{r.status && r.status.startsWith('DNF') && <span className="tag dnf" title={r.status}>DNF</span>} <TransferTag row={r} /></td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
          </div>
        </div>
      )}

      {active === 'starting_lineup' && panelData.starting_lineup && (
        <div className="box">
          <div className="box-title">DAYTONA 500 — STARTING LINEUP</div>
          <p className="muted" style={{ marginTop: 0 }}>{panelData.starting_lineup.starting_lineup.length} starters &middot; <span className="open-car-dot" style={{ marginLeft: 0, marginRight: '0.35rem' }} />open car</p>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Pos</th><th>#</th><th>Driver</th><th>Team</th></tr></thead>
              <tbody>
                {panelData.starting_lineup.starting_lineup.map((r) => (
                  <tr key={r.driver} className={r.pos <= 2 ? 'lead-row' : ''}>
                    <td className="pos-num">{r.pos}</td>
                    <td><NumberBadge number={r.number} colors={r.number_colors} driverName={r.driver} size="sm" /></td>
                    <td>
                      <DriverNameLink name={r.driver} onOpen={openDriver} />
                      <OpenCarDot row={r} />
                      {r.sent_to_rear && <span className="muted" style={{ fontSize: '0.85em' }}>{' '}&middot; to the rear</span>}
                    </td>
                    <td><TeamNameLink name={r.team} onOpen={openTeam} /></td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
          {panelData.starting_lineup.dnq_results.length > 0 && (
            <div>
              <div className="section-heading">DID NOT QUALIFY</div>
              <ul className="list-clean">
                {panelData.starting_lineup.dnq_results.map((q) => (
                  <li key={q.driver}>
                    <NumberBadge number={q.number} colors={q.number_colors} driverName={q.driver} size="sm" /> <DriverNameLink name={q.driver} onOpen={openDriver} /> — <TeamNameLink name={q.team} onOpen={openTeam} />
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {eventsView && (
        <RaceEventsModal key={eventsView.title} title={eventsView.title} trackType="superspeedway" events={eventsView.events} rows={eventsView.rows}
          scheduledLaps={eventsView.laps} onClose={() => { setEventsView(watchQueue[0] || null); setWatchQueue(watchQueue.slice(1)); }} />
      )}
    </MultiEventCard>
  );
}
