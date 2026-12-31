import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import { useNameCardModals } from '../../components/useNameCardModals';
import { Film } from './Documentaries';

const label = (f) => `${f.name}${f.part ? `, Part ${f.part}` : ''} (${f.year})`;

/** Careers that are over, start to finish. Real ones fill in until enough
 * drivers have retired. */
export default function DriverDocumentaries({ start = null }) {
  const [id, setId] = useState(start);
  const { data, error, loading, refetch } = useApiData(() => api.driverDocumentary(id), [id]);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  if (!data.films.length) return <div className="box"><div className="box-title">DRIVER DOCUMENTARIES</div><EmptyState>When a driver with 15 wins or a championship retires, the documentary will be here.</EmptyState></div>;
  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title">DRIVER DOCUMENTARIES</div>
        <select value={data.id} onChange={(e) => setId(e.target.value)} aria-label="Driver">{data.films.map((f) => <option key={f.id} value={f.id}>{label(f)}</option>)}</select>
      </div>
      {data.missing ? <EmptyState>There isn&apos;t enough left in the books to tell this one.</EmptyState>
        : <Film data={data} header={`THE CAREER OF ${data.name.toUpperCase()}${data.part ? `, PART ${data.part}` : ''}`} openDriver={openDriver} openTeam={openTeam} />}
      <Modals />
    </div>
  );
}
