import React from 'react';
import { api } from '../../api/client';
import { useApiData, seriesName } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { useNameCardModals } from '../../components/useNameCardModals';
import { useYearSort, sortByYear, YearSortToggle } from '../../components/YearSort';
import SortTable from '../../components/SortTable';

// History -> Manufacturers: every make that has raced in the league (with
// the seasons it competed) and each completed season's manufacturer champion.
export default function ManufacturerHistory() {
  const { data, error, loading, refetch } = useApiData(() => api.historyManufacturers(), []);
  const { openManufacturer, Modals } = useNameCardModals();
  const [dir, setDir] = useYearSort();
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;

  const makeLink = (name) => (
    <button className="driver-name-link" onClick={() => openManufacturer(name)}>{name}</button>
  );

  return (
    <div>
      <div className="box">
        <div className="box-title">MANUFACTURERS</div>
        {data.manufacturers.length === 0 ? (
          <EmptyState>No {seriesName('cup')} races have been run yet.</EmptyState>
        ) : (
          <>
            <div className="table-scroll">
              <SortTable>
                <thead>
                  <tr><th>Manufacturer</th><th>Years Competed</th><th>Seasons</th><th>Wins</th><th>Titles</th></tr>
                </thead>
                <tbody>
                  {data.manufacturers.map((row) => (
                    <tr key={row.manufacturer}>
                      <td>
                        {makeLink(row.manufacturer)}
                        {!row.active && <span className="tag" style={{ marginLeft: '0.375rem' }} title="No longer competing">Former</span>}
                      </td>
                      <td>{row.years}</td>
                      <td>{row.seasons}</td>
                      <td>{row.wins}</td>
                      <td>{row.titles}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
          </>
        )}
      </div>

      <div className="box">
        <div className="box-title">MANUFACTURER CHAMPIONS</div>
        {data.champions.length === 0 ? (
          <EmptyState>No seasons have been completed yet.</EmptyState>
        ) : (
          <>
          <YearSortToggle dir={dir} onChange={setDir} />
          <div className="table-scroll">
            <SortTable className="freeze-year">
              <thead>
                <tr><th>Year</th><th>Champion</th><th>Wins</th><th>Points</th><th>Runner-Up</th></tr>
              </thead>
              <tbody>
                {sortByYear(data.champions, dir).map((row) => (
                  <tr key={row.year}>
                    <td className="pos-num">{row.year}</td>
                    <td>{makeLink(row.manufacturer)}</td>
                    <td>{row.wins}</td>
                    <td>{row.points}</td>
                    <td>{row.runner_up ? makeLink(row.runner_up) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </SortTable>
          </div>
          </>
        )}
      </div>
      <Modals />
    </div>
  );
}
