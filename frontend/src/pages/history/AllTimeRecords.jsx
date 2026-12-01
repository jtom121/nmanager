import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData, useSeriesInfo } from '../../api/useApiData';
import { Loading, ErrorBox } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';

const SUB_TABS = [
  'Most Wins (Season)',
  'Most Wins (Career)',
  'Most Championships',
  'Most Starts',
  'Age Records',
];

export default function AllTimeRecords() {
  const seriesInfo = useSeriesInfo();
  const [subTab, setSubTab] = useState('Most Wins (Season)');
  const { data, error, loading, refetch } = useApiData(() => api.allTimeRecords(), []);
  const { openDriver, Modals } = useNameCardModals();

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;

  return (
    <div>
      <Modals />
      <div className="nav-row" style={{ flexWrap: 'wrap', gap: '0.25rem' }}>
        {SUB_TABS.map((t) => (
          <button
            key={t}
            className={`nav-btn${subTab === t ? ' active' : ''}`}
            onClick={() => setSubTab(t)}
          >
            {t}
          </button>
        ))}
      </div>

      {subTab === 'Most Wins (Season)' && (
        <div className="box">
          <div className="box-title">MOST WINS IN A SINGLE SEASON</div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr><th>#</th><th>Driver</th><th>Year</th><th>Wins</th></tr>
              </thead>
              <tbody>
                {data.most_wins_season.map((row, i) => (
                  <tr key={i}>
                    <td className="pos-num">{i + 1}</td>
                    <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                    <td>{row.year}</td>
                    <td>{row.wins}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subTab === 'Most Wins (Career)' && (
        <div>
          {[
            { title: 'MOST CUP SERIES WINS', rows: data.most_wins_career },
            { title: 'MOST NATIONAL SERIES WINS', rows: data.most_wins_national || [] },
            { title: 'MOST TRUCK SERIES WINS', rows: data.most_wins_truck || [] },
            { title: 'MOST ARCA SERIES WINS', rows: data.most_wins_arca || [] },
            ...(data.most_wins_other || []).map((entry) => ({
              title: `MOST ${seriesInfo.name(entry.key).toUpperCase()} WINS`, rows: entry.rows,
            })),
          ].map(({ title, rows }) => (
            <div className="box" key={title}>
              <div className="box-title">{title}</div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr><th>#</th><th>Driver</th><th>Wins</th></tr>
                  </thead>
                  <tbody>
                    {rows.map((row, i) => (
                      <tr key={i}>
                        <td className="pos-num">{i + 1}</td>
                        <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                        <td>{row.wins}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}

      {subTab === 'Most Championships' && (
        <div>
          <div className="box">
            <div className="box-title">MOST CHAMPIONSHIPS — DRIVER</div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr><th>#</th><th>Driver</th><th>Championships</th></tr>
                </thead>
                <tbody>
                  {data.most_champ_driver.map((row, i) => (
                    <tr key={i}>
                      <td className="pos-num">{i + 1}</td>
                      <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                      <td>{row.championships}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="box">
            <div className="box-title">MOST CHAMPIONSHIPS — TEAM</div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr><th>#</th><th>Team</th><th>Championships</th></tr>
                </thead>
                <tbody>
                  {data.most_champ_team.map((row, i) => (
                    <tr key={i}>
                      <td className="pos-num">{i + 1}</td>
                      <td>{row.team}</td>
                      <td>{row.championships}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {subTab === 'Most Starts' && (
        <div>
          {[
            { title: 'MOST CUP SERIES STARTS', rows: data.most_starts?.cup || [] },
            { title: 'MOST NATIONAL SERIES STARTS', rows: data.most_starts?.national || [] },
            { title: 'MOST TRUCK SERIES STARTS', rows: data.most_starts?.truck || [] },
          ].map(({ title, rows }) => (
            <div className="box" key={title}>
              <div className="box-title">{title}</div>
              {rows.length === 0 ? (
                <p className="muted">No starts recorded yet.</p>
              ) : (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr><th>#</th><th>Driver</th><th>Starts</th></tr>
                    </thead>
                    <tbody>
                      {rows.map((row, i) => (
                        <tr key={row.driver}>
                          <td className="pos-num">{i + 1}</td>
                          <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                          <td>{row.starts}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {subTab === 'Age Records' && (
        <div>
          <div className="box">
            <div className="box-title">YOUNGEST RACE WINNERS</div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr><th>#</th><th>Driver</th><th>Age</th><th>Year</th><th>Race</th></tr>
                </thead>
                <tbody>
                  {data.youngest_winners.map((row, i) => (
                    <tr key={i}>
                      <td className="pos-num">{i + 1}</td>
                      <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                      <td>{row.age}</td>
                      <td>{row.year}</td>
                      <td>{row.race}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="box">
            <div className="box-title">OLDEST RACE WINNERS</div>
            <div className="table-scroll">
              <table>
                <thead>
                  <tr><th>#</th><th>Driver</th><th>Age</th><th>Year</th><th>Race</th></tr>
                </thead>
                <tbody>
                  {data.oldest_winners.map((row, i) => (
                    <tr key={i}>
                      <td className="pos-num">{i + 1}</td>
                      <td><DriverNameLink name={row.driver} onOpen={openDriver} /></td>
                      <td>{row.age}</td>
                      <td>{row.year}</td>
                      <td>{row.race}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
