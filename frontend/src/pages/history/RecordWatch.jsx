import React from 'react';
import { api } from '../../api/client';
import { useApiData } from '../../api/useApiData';
import { Loading, ErrorBox } from '../../components/Common';
import { DriverNameLink } from '../../components/DriverCardModal';
import NumberBadge from '../../components/NumberBadge';
import SortTable from '../../components/SortTable';

// Who's closing in on which records (backend/app/simulation/driver_stats.py).

const GROUPS = [
  ['CLOSING IN', ['On Pace', 'Long Shot'], 'Nobody is close to a big record right now.'],
  ['RECORD HOLDERS', ['Record'], null],
  ['A LONG WAY OFF', ['Off Pace'], null],
];
const number = (n) => Number(n).toLocaleString('en-US');

function Row({ row, onOpenDriver }) {
  const share = Math.min(100, (row.have / Math.max(1, row.record)) * 100);
  return (
    <div className="rival-row">
      <div className="rival-line">
        <span className="story-title">{row.title}</span>
        <span className={`level-tag pace-${row.status.toLowerCase().replace(' ', '-')}`}>{row.status.toUpperCase()}</span>
      </div>
      <div className="rival-line">
        <span className="rival-names">
          <NumberBadge number={row.number} colors={row.number_colors} driverName={row.driver} size="sm" />
          <DriverNameLink name={row.driver} onOpen={onOpenDriver} />
        </span>
        <span className="heat-value"><span className="pos-num">{number(row.have)}</span>{row.status !== 'Record' && <span className="muted"> of {number(row.record)}</span>}</span>
      </div>
      {row.status !== 'Record' && <div className="heat-bar"><i className="gold" style={{ width: `${share}%` }} /></div>}
      <div className="record-note">{row.text}</div>
      {row.holder && <div className="muted">Record: {row.holder}</div>}
    </div>
  );
}

export default function RecordWatch({ onOpenDriver }) {
  const { data, error, loading } = useApiData(() => api.recordWatch(), []);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  return (
    <div>
      {GROUPS.map(([title, kinds, empty]) => {
        const rows = data.watch.filter((w) => kinds.includes(w.status));
        if (!rows.length && !empty) return null;
        return (
          <div className="box" key={title}>
            <div className="box-title">{title}</div>
            {rows.length ? rows.map((r) => <Row key={r.title} row={r} onOpenDriver={onOpenDriver} />) : <p className="muted">{empty}</p>}
          </div>
        );
      })}
      {data.climbing.length > 0 && (
        <div className="box">
          <div className="box-title">MOVING UP THE CUP WINS LIST</div>
          <div className="table-scroll">
            <SortTable>
              <thead><tr><th>Rank</th><th>#</th><th>Driver</th><th>Wins</th><th>To Move Up</th></tr></thead>
              <tbody>
                {data.climbing.map((c) => (
                  <tr key={c.driver}>
                    <td className="pos-num">{c.place}</td>
                    <td><NumberBadge number={c.number} colors={c.number_colors} driverName={c.driver} size="sm" /></td>
                    <td><DriverNameLink name={c.driver} onOpen={onOpenDriver} /></td>
                    <td>{c.wins}</td>
                    <td>{c.need} more to pass {c.next}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
        </div>
      )}
    </div>
  );
}
