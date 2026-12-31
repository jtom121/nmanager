import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData, useSeriesInfo } from '../../api/useApiData';
import { Loading, ErrorBox } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import SortTable from '../../components/SortTable';
import RecordWatch from './RecordWatch';

const SUB_TABS = [
  'Record Watch',
  'Most Wins (Career)',
  'Most Championships',
  'Most Starts',
];

// (Record Watch has its own numbers, so the lists aren't worked out for it.)
export default function AllTimeRecords() {
  const [subTab, setSubTab] = useState('Record Watch');
  const { openDriver, Modals } = useNameCardModals();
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
      {subTab === 'Record Watch' ? <RecordWatch onOpenDriver={openDriver} /> : <RecordLists subTab={subTab} openDriver={openDriver} />}
    </div>
  );
}

function RecordLists({ subTab, openDriver }) {
  const seriesInfo = useSeriesInfo();
  const { data, error, loading, refetch } = useApiData(() => api.allTimeRecords(), []);

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  const active = new Set(data.active);

  return (
    <div>
      <p className="muted record-key"><span className="active-dot" /> Active</p>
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
                <SortTable>
                  <thead>
                    <tr><th>#</th><th>Driver</th><th>Wins</th></tr>
                  </thead>
                  <tbody>
                    {rows.map((row, i) => (
                      <tr key={i}>
                        <td className="pos-num">{i + 1}</td>
                        <td><DriverNameLink name={row.driver} onOpen={openDriver} />{active.has(row.driver) && <span className="active-dot" role="img" aria-label="Active" title="Active" />}</td>
                        <td>{row.wins}</td>
                      </tr>
                    ))}
                  </tbody>
                </SortTable>
              </div>
            </div>
          ))}
        </div>
      )}

      {subTab === 'Most Championships' && (
        <div>
          {[
            { title: 'MOST CUP SERIES CHAMPIONSHIPS', rows: data.most_champ_driver },
            ...(data.most_champ_other || []).map((entry) => ({
              title: `MOST ${seriesInfo.name(entry.key).toUpperCase()} CHAMPIONSHIPS`, rows: entry.rows,
            })),
          ].map(({ title, rows }) => (
            <div className="box" key={title}>
              <div className="box-title">{title}</div>
              {rows.length === 0 ? (
                <p className="muted">No champions yet.</p>
              ) : (
                <div className="table-scroll">
                  <SortTable>
                    <thead>
                      <tr><th>#</th><th>Driver</th><th>Championships</th></tr>
                    </thead>
                    <tbody>
                      {rows.map((row, i) => (
                        <tr key={i}>
                          <td className="pos-num">{i + 1}</td>
                          <td><DriverNameLink name={row.driver} onOpen={openDriver} />{active.has(row.driver) && <span className="active-dot" role="img" aria-label="Active" title="Active" />}</td>
                          <td>{row.championships}</td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {subTab === 'Most Starts' && (
        <div>
          {(data.most_starts_all || []).map((entry) => ({
            title: `MOST ${seriesInfo.name(entry.key).toUpperCase()} STARTS`, rows: entry.rows,
          })).map(({ title, rows }) => (
            <div className="box" key={title}>
              <div className="box-title">{title}</div>
              {rows.length === 0 ? (
                <p className="muted">No starts recorded yet.</p>
              ) : (
                <div className="table-scroll">
                  <SortTable>
                    <thead>
                      <tr><th>#</th><th>Driver</th><th>Starts</th></tr>
                    </thead>
                    <tbody>
                      {rows.map((row, i) => (
                        <tr key={row.driver}>
                          <td className="pos-num">{i + 1}</td>
                          <td><DriverNameLink name={row.driver} onOpen={openDriver} />{active.has(row.driver) && <span className="active-dot" role="img" aria-label="Active" title="Active" />}</td>
                          <td>{row.starts}</td>
                        </tr>
                      ))}
                    </tbody>
                  </SortTable>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

    </div>
  );
}
