import { Link } from 'react-router-dom';
import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox } from '../components/Common';
import HighlightedText from '../components/HighlightedText';
import { DriverNameLink, DriverFlag } from '../components/DriverCardModal';
import NumberBadge from '../components/NumberBadge';
import { useNameCardModals } from '../components/useNameCardModals';
import { ordinal } from '../format';
import AutosaveNotice from '../components/AutosaveNotice';
import { OtherSeriesMoves } from '../components/SillySeasonBits';

// One recap line: the car's number badge (or a blank of the same width
// when other lines in the section have one), a headline and a detail.
function RecapCard({ card, badgeSpace, names }) {
  return (
    <div className="recap-card">
      {card.number ? (
        <span className="recap-card-badge"><NumberBadge number={card.number} colors={card.number_colors} size="lg" /></span>
      ) : badgeSpace ? <span className="recap-card-badge recap-card-badge-blank" /> : null}
      <div className="recap-card-text">
        <div className="recap-card-headline"><HighlightedText text={card.headline} {...names} /></div>
        {card.detail && <div className="recap-card-detail"><HighlightedText text={card.detail} {...names} /></div>}
      </div>
    </div>
  );
}

function RecapSection({ title, cards, names, empty }) {
  if (!cards?.length && !empty) return null;
  const badgeSpace = (cards || []).some((c) => c.number);
  const list = cards || [];
  // The title stays with the first line, so a column never ends on a
  // heading.
  return (
    <section className="recap-section">
      <div className="recap-keep">
        <h3 className="recap-section-title">{title}</h3>
        {list.length
          ? <RecapCard card={list[0]} badgeSpace={badgeSpace} names={names} />
          : <p className="recap-empty">{empty}</p>}
      </div>
      {list.slice(1).map((card, i) => <RecapCard key={i} card={card} badgeSpace={badgeSpace} names={names} />)}
    </section>
  );
}

/**
 * The Season Recap board: the season's champions and everything that
 * happened in the offseason after it (built by the backend's
 * build_offseason_recap()). Used by the Offseason page and the Silly
 * Seasons history lookup.
 */
export function SeasonRecapBoard({ recap, sillySeasonEnabled = true, knownNames, knownTeamNames, knownManufacturerNames }) {
  const { openDriver, openTeam, openManufacturer, Modals } = useNameCardModals();
  if (!recap) return null;
  const names = {
    knownNames, knownTeamNames, knownManufacturerNames,
    onOpenDriver: openDriver, onOpenTeam: openTeam, onOpenManufacturer: openManufacturer,
  };
  const year = recap.year;
  return (
    <div className="recap-board">
      <h2 className="recap-title">{year} SEASON RECAP</h2>
      {/* One flow in two balanced columns (CSS columns): a section can
          continue from the bottom of the left column to the top of the
          right one, so the columns come out the same height. */}
      <div className="recap-columns">
          {recap.champions?.length > 0 && (
            <section className="recap-section recap-keep">
              <h3 className="recap-section-title">{year} NASCAR CHAMPIONS</h3>
              <div className="recap-champions">
                {recap.champions.map((c) => (
                  <div className="recap-champion" key={c.series}>
                    <span className="recap-champion-series">{c.series}</span>
                    <span className="recap-card-badge">
                      {c.number && <NumberBadge number={c.number} colors={c.number_colors} size="lg" />}
                    </span>
                    <span className="recap-champion-name"><DriverNameLink name={c.driver} onOpen={openDriver} /></span>
                  </div>
                ))}
              </div>
            </section>
          )}
          <RecapSection title="CHARTER MARKET" cards={recap.charter} names={names} />
          <RecapSection title="MANUFACTURER NEWS" cards={recap.manufacturer} names={names} />
          <RecapSection title="FREE AGENCY" cards={recap.free_agents} names={names} />
          <RecapSection title="OTHER NEWS" cards={recap.other} names={names} />
          <RecapSection title="RETIREMENTS" cards={recap.retirements} names={names} />
          {!sillySeasonEnabled && (
            <section className="recap-section recap-keep">
              <h3 className="recap-section-title">SILLY SEASON</h3>
              <p className="recap-empty">
                Silly Season was off, so nobody was moved, signed, promoted, or reassigned automatically. Head to
                the Editor to make whatever roster changes you want.
              </p>
            </section>
          )}
          {sillySeasonEnabled && (
            <RecapSection title="SILLY SEASON" cards={recap.signings} names={names} empty="No full-time rides changed hands." />
          )}
          <RecapSection title="MINOR SIGNINGS" cards={recap.minor_signings} names={names} />
          <RecapSection title="CONTRACT EXTENSIONS" cards={recap.extensions} names={names} />
          <RecapSection title="MOVING UP" cards={recap.development} names={names} />
          {sillySeasonEnabled && <OtherSeriesMoves year={year} />}
          <RecapSection
            title={`${year + 1} SCHEDULE CHANGES`}
            cards={(recap.schedule || []).map((item) => ({ headline: item.title, detail: item.detail }))}
            names={names}
            empty="No changes to next season's schedule."
          />
      </div>
      <Modals />
    </div>
  );
}

function SillySeasonResults({ result }) {
  const { teamStatus } = useGame();
  const payout = result.player_season_payout;
  return (
    <div>
      <AutosaveNotice autosave={result.autosave} />
      {teamStatus && (
        <div className="box">
          <div className="box-title">{teamStatus.team_name.toUpperCase()}</div>
          {(payout?.cars || []).map((car) => (
            <p key={car.number} style={{ margin: '0.25rem 0' }}>
              The #{car.number} finished <strong className="gold">{ordinal(car.position)}</strong> in {result.completed_year} owner points
              with {car.points}, worth ${car.payout.toLocaleString()} from the points fund.
            </p>
          ))}
          <p style={{ marginBottom: 0 }}>
            <span className="muted">For {result.new_year}: </span>
            {teamStatus.cars.map((c, i) => (
              <React.Fragment key={c.number}>{i > 0 && ', '}<NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /> {c.driver || <span className="gold">no driver yet</span>}</React.Fragment>
            ))}
          </p>
          <div className="cta-row"><Link to="/my-team" className="cta secondary" style={{ textDecoration: 'none' }}>MY TEAM</Link></div>
        </div>
      )}
      <div className="cta-row"><Link to={`/history?documentary=${result.completed_year}`} className="cta" style={{ textDecoration: 'none' }}>{result.completed_year} DOCUMENTARY</Link></div>
      <NewFilms year={result.completed_year} />
      <SeasonRecapBoard
        recap={result.offseason_recap}
        sillySeasonEnabled={result.silly_season_enabled}
        knownNames={result.known_driver_names || []}
        knownTeamNames={result.known_team_names || []}
        knownManufacturerNames={result.known_manufacturer_names || []}
      />

      <div className="box">
        <div className="box-title">{result.new_year} SEASON</div>
        <p>The league has advanced to {result.new_year}. Head to Race Weekend to begin the new season.</p>
      </div>
    </div>
  );
}

// A comma-separated list whose items can hold flags.
function withFlags(items, render) {
  return items.map((item, i) => <React.Fragment key={i}>{i ? ', ' : ''}{render(item)}</React.Fragment>);
}

/** What Silly Season will do to the player's team, so nobody leaves
 * without warning. */
function PlayerTeamPreview({ preview }) {
  if (!preview) return null;
  const { leaving = [], staying = [], cc_leaving: ccLeaving = [], dev_ending: devEnding = [], arriving = [] } = preview;
  const nothing = !leaving.length && !ccLeaving.length && !devEnding.length && !arriving.length && !staying.length && !preview.switching_to;
  return (
    <div className="box decisions-box" style={{ marginTop: '0.75rem' }}>
      <div className="box-title">YOUR TEAM AT SILLY SEASON</div>
      {nothing && <p className="muted" style={{ margin: 0 }}>Everyone on your team stays.</p>}
      {leaving.length > 0 && (
        <p style={{ color: 'var(--gold)' }}>
          Leaving: {withFlags(leaving, (l) => <>{l.name}<DriverFlag name={l.name} /> ({l.why})</>)}.
        </p>
      )}
      {staying.length > 0 && <p className="muted">Staying: {withFlags(staying, (l) => <>{l.name}<DriverFlag name={l.name} /> ({l.why})</>)}.</p>}
      {ccLeaving.length > 0 && <p className="muted">Crew chiefs whose contracts end: {ccLeaving.map((c) => `${c.name} (#${c.car})`).join(', ')}.</p>}
      {devEnding.length > 0 && <p className="muted">Development deals ending: {devEnding.join(', ')}.</p>}
      {arriving.length > 0 && <p className="muted">Joining: {withFlags(arriving, (a) => <>{a.name}<DriverFlag name={a.name} /> from {a.from_team} (#{a.car})</>)}.</p>}
      {preview.switching_to && <p className="muted">Switching manufacturers to {preview.switching_to}.</p>}
      {(leaving.length > 0 || ccLeaving.length > 0 || devEnding.length > 0) && (
        <div className="cta-row" style={{ marginTop: '0.5rem' }}>
          <Link to="/my-team" className="cta secondary" style={{ textDecoration: 'none' }}>RE-SIGN ON MY TEAM</Link>
        </div>
      )}
    </div>
  );
}

/** The driver documentaries that came out after this season. */
function NewFilms({ year }) {
  const { data } = useApiData(() => api.driverDocumentaries(), [year]);
  const fresh = (data?.films || []).filter((f) => f.out === year);
  if (!fresh.length) return null;
  return (
    <div className="cta-row">
      {fresh.map((f) => <Link key={f.id} to={`/history?film=${encodeURIComponent(f.id)}`} className="cta secondary" style={{ textDecoration: 'none' }}>{f.name.toUpperCase()}{f.part ? `, PART ${f.part}` : ''}</Link>)}
    </div>
  );
}

export default function OffseasonPage() {
  const { refreshMenuState, refreshTeamStatus } = useGame();
  const { data: status, error: statusError, loading: statusLoading, refetch } = useApiData(
    () => api.offseasonStatus(),
    []
  );
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState(null);
  const [result, setResult] = useState(null);

  const handleRun = async () => {
    setRunning(true);
    setRunError(null);
    try {
      const res = await api.runSillySeason();
      setResult(res);
      refreshMenuState();
      refreshTeamStatus();
    } catch (err) {
      setRunError(err);
    } finally {
      setRunning(false);
    }
  };

  if (result) return <SillySeasonResults result={result} />;

  if (statusLoading) return <Loading />;
  if (statusError) return <ErrorBox error={statusError} onRetry={refetch} />;
  if (!status) return null;

  if (!status.season_complete) {
    return (
      <div className="box">
        <div className="box-title">OFFSEASON</div>
        <p>The {status.current_year} season isn't finished yet. Complete every race weekend before running Silly Season.</p>
      </div>
    );
  }

  return (
    <div className="box">
      <div className="box-title">{status.current_year} OFFSEASON</div>
      {status.silly_season_enabled ? (
        <p>
          The {status.current_year} season is complete. Running Silly Season will process retirements,
          driver signings, contract extensions, the charter market, and manufacturer changes, then
          advance the league to {status.current_year + 1}.
        </p>
      ) : (
        <p>
          The {status.current_year} season is complete. Silly Season is turned off for this league —
          completing the offseason will still age up drivers, count down contracts, and handle
          already-committed retirements and contract expirations, but no driver will be moved, signed,
          promoted, or reassigned automatically. Use the Editor afterward to move/edit/retire drivers,
          promote prospects, and create/close/edit teams yourself, then advance the league to {status.current_year + 1}.
        </p>
      )}
      <PlayerTeamPreview preview={status.player_team} />
      <ErrorBox error={runError} onRetry={handleRun} />
      <div className="cta-row">
        <button className="cta" onClick={handleRun} disabled={running}>
          {running
            ? (status.silly_season_enabled ? 'RUNNING SILLY SEASON...' : 'CUSTOMIZING OFFSEASON...')
            : (status.silly_season_enabled ? 'RUN SILLY SEASON' : 'CUSTOMIZE SILLY SEASON')}
        </button>
      </div>
    </div>
  );
}
