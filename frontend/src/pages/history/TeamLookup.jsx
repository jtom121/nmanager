import React, { useState } from 'react';
import { api } from '../../api/client';
import { Loading, ErrorBox, LookupIndex } from '../../components/Common';
import { useApiData } from '../../api/useApiData';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import NumberBadge from '../../components/NumberBadge';
import StarRating from '../../components/StarRating';
import { TeamProfileTop, TeamTabs } from '../../components/TeamCardModal';
import { OwnedCards } from '../../components/TradingCards';
import { ManufacturerNameLink } from '../../components/ManufacturerCardModal';
import SortTable from '../../components/SortTable';

export default function TeamLookup() {
  const [query, setQuery] = useState('');
  const [team, setTeam] = useState(null);
  const [tab, setTab] = useState('overview');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const { openDriver, Modals } = useNameCardModals();
  const { data: index } = useApiData(() => api.historyTeamIndex(), []);

  const search = async (name) => {
    const target = (typeof name === 'string' ? name : query).trim();
    if (!target) return;
    setLoading(true);
    setError(null);
    try {
      const result = await api.historyTeam(target);
      setTeam(result);
    } catch (err) {
      setError(err);
      setTeam(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="box">
      <div className="box-title">TEAM LOOKUP</div>
      <div className="search-row">
        <input
          type="text"
          placeholder="Enter team name..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && search()}
        />
        <button className="cta" onClick={() => search()} disabled={loading}>SEARCH</button>
      </div>

      {loading && <Loading />}
      <ErrorBox error={error} />

      {!team && !loading && (
        <LookupIndex items={index} filter={query} onPick={(name) => search(name)} />
      )}

      {team && (
        <div>
          <div className="cta-row" style={{ marginTop: '0.5rem' }}>
            <button className="cta secondary" onClick={() => { setTeam(null); setTab('overview'); setQuery(''); }}>ALL TEAMS</button>
          </div>
          <TeamProfileTop
            team={team}
            belowHeader={<TeamTabs tab={tab} setTab={setTab} />}
            hideDetails={tab !== 'overview'}
            renderOwner={(o) => (o.is_driver ? <DriverNameLink name={o.name} onOpen={openDriver} /> : o.name)}
          />

          {tab === 'trophies' && <OwnedCards team={team.name} />}
          {tab === 'overview' && <>
          {team.is_active && (
            <div>
              <div className="section-heading">CURRENT LINEUP</div>
              {team.current_lineup.length === 0 ? (
                <p className="muted">No active cars.</p>
              ) : (
                <ul className="list-clean">
                  {team.current_lineup.map((seat) => (
                    <li key={seat.number}>
                      <NumberBadge number={seat.number} colors={seat.number_colors} driverName={seat.driver} size="sm" />{' '}
                      {seat.driver !== 'Open' ? (
                        <DriverNameLink name={seat.driver} onOpen={openDriver} />
                      ) : seat.driver}
                      {seat.driver !== 'Open' && seat.skill != null && <>{' '}<StarRating value={seat.skill} /></>}
                      {' '}<span className="tag">{seat.status}</span>
                      {seat.position != null && <span className="muted">{' '}&middot; P{seat.position} &middot; {seat.points} pts{seat.wins ? ` \u00b7 ${seat.wins} win${seat.wins === 1 ? '' : 's'}` : ''}</span>}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {team.is_active && team.prospects && team.prospects.length > 0 && (
            <div>
              <div className="section-heading">PROSPECTS</div>
              <ul className="list-clean">
                {team.prospects.map((p) => (
                  <li key={p.name}>
                    {p.number != null && <><NumberBadge number={p.number} colors={p.number_colors} driverName={p.name} size="sm" />{' '}</>}
                    <DriverNameLink name={p.name} onOpen={openDriver} />
                    {p.skill != null && <>{' '}<StarRating value={p.skill} /></>}
                    {' '}<span className="muted">&middot; {p.series}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {team.championship_log && team.championship_log.length > 0 && (
            <div>
              <div className="section-heading">CHAMPIONSHIPS</div>
              <ul className="list-clean">
                {team.championship_log.map((c, i) => (
                  <li key={i}>
                    <strong>{c.year}</strong> &middot;{' '}
                    <NumberBadge number={c.number} colors={c.number_colors} size="sm" />{' '}
                    <DriverNameLink name={c.driver} onOpen={openDriver} />
                  </li>
                ))}
              </ul>
            </div>
          )}

          {team.win_log && team.win_log.length > 0 && (
            <div>
              <div className="section-heading">RACE WINS</div>
              <div className="table-scroll" style={{ maxHeight: '20rem', overflowY: 'auto' }}>
                <SortTable className="freeze-year">
                  <thead>
                    <tr><th>Year</th><th>Race</th><th>#</th><th>Driver</th></tr>
                  </thead>
                  <tbody>
                    {team.win_log.map((w, i) => (
                      <tr key={i}>
                        <td>{w.year}</td>
                        <td>{w.race_name}</td>
                        <td><NumberBadge number={w.number} colors={w.number_colors} size="sm" /></td>
                        <td><DriverNameLink name={w.driver} onOpen={openDriver} /></td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
          )}

          {team.driver_history.length > 0 && (
            <div>
              <div className="section-heading">DRIVERS IN TEAM HISTORY</div>
              <div className="table-scroll">
                <SortTable>
                  <thead>
                    <tr><th>#</th><th>Driver</th><th>Years</th><th>Starts</th><th>Wins</th><th>T5</th><th>T10</th></tr>
                  </thead>
                  <tbody>
                    {team.driver_history.map((d) => (
                      <tr key={d.driver}>
                        <td>
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                            {d.numbers.map((n, i) => (
                              <NumberBadge key={i} number={n} colors={d.number_colors_list?.[i]} size="sm" />
                            ))}
                          </div>
                        </td>
                        <td><DriverNameLink name={d.driver} onOpen={openDriver} /></td>
                        <td>{d.years.length > 1 ? `${d.years[0]}-${d.years[d.years.length - 1]}` : d.years[0]}</td>
                        <td>{d.starts}</td>
                        <td>{d.wins}</td>
                        <td>{d.top5}</td>
                        <td>{d.top10}</td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
          )}

          {team.manufacturer_history && team.manufacturer_history.length > 0 && (
            <div>
              <div className="section-heading">MANUFACTURER HISTORY</div>
              <ul className="list-clean">
                {[...team.manufacturer_history].reverse().map((m, i) => (
                  <li key={i}>
                    <ManufacturerNameLink name={m.manufacturer} /> &middot; {m.start_year === m.end_year ? m.start_year : `${m.start_year}\u2013${m.end_year}`}
                  </li>
                ))}
              </ul>
            </div>
          )}

          </>}
          <Modals />
        </div>
      )}
    </div>
  );
}
