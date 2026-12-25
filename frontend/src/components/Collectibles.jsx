import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from './Common';
import { Overlay } from './TradingCards';
import { Search, plural } from './Trophies';
import { COLLECTIBLE_ART } from './collectibleArt';

// (The secret one's a plain box until it's collected.)
function Keepsake({ id, locked }) {
  const art = { __html: COLLECTIBLE_ART[locked && id === 'gnome' ? 'secret' : id] || '' };
  return (
    <svg className={`trophy keepsake${locked ? ' locked' : ''}`} viewBox="-6 -4 132 158" aria-hidden="true">
      <g className="rim" dangerouslySetInnerHTML={art} />
      <g className="art" dangerouslySetInnerHTML={art} />
    </svg>
  );
}

function Spot({ item, onOpen }) {
  const got = item.count > 0;
  return (
    <button type="button" className={`trophy-spot${got ? '' : ' not'}`} onClick={() => onOpen(item)}
      aria-label={`${item.name || 'Not collected yet'}. ${item.how}${got ? `. Collected ${plural(item.count, 'time')}` : ''}`}>
      <span className="trophy-stand">
        <Keepsake id={item.id} locked={!got} />
        {item.count > 1 && <span className="trophy-count">{item.count.toLocaleString()}×</span>}
        {item.new && <span className="keepsake-new">NEW</span>}
      </span>
      <span className="trophy-name">{item.name || '???'}</span>
      <span className="keepsake-how">{item.how}</span>
      {item.first && <span className="keepsake-year">{item.count > 1 ? `First in ${item.first}` : item.first}</span>}
    </button>
  );
}

function KeepsakeModal({ item, holder, onClose }) {
  const got = item.count > 0;
  const { data, error, loading, refetch } = useApiData(() => (got ? api.collectible(item.id, holder) : Promise.resolve(null)), [item.id, holder?.name, got]);
  return (
    <Overlay onClose={onClose} label={item.name || 'Not collected yet'}>
      <div className="trophy-detail">
        <Keepsake id={item.id} locked={!got} />
        <div className={got ? 'won' : ''}>
          <h2>{item.name || '???'}</h2>
          <p className="muted" style={{ margin: 0 }}>{item.how}. {got ? `Collected ${plural(item.count, 'time')}` : 'Not collected yet'}</p>
          {loading && <Loading />}
          {error && <ErrorBox error={error} onRetry={refetch} />}
          {data?.times.length > 0 && (
            <>
              <dl className="trophy-wins keepsake-times">
                {data.times.map((t, i) => (
                  <div key={i}>
                    <dt>{t.year || '\u2014'}</dt>
                    <dd>{t.drivers.join(', ')}{t.drivers.length > 0 && t.note && <br />}{t.note && <span className={t.drivers.length ? 'muted' : ''}>{t.note}</span>}{!t.drivers.length && !t.note && 'Collected'}</dd>
                  </div>
                ))}
              </dl>
              {data.count > data.times.length && <p className="muted">The latest {data.times.length} of {data.count.toLocaleString()}.</p>}
            </>
          )}
        </div>
      </div>
    </Overlay>
  );
}

/** The Collectibles page: the player's own (or the whole league's, for someone watching), or anyone picked in the search. */
export function CollectiblesPage() {
  const [who, setWho] = useState(null);
  const [open, setOpen] = useState(null);
  const { data, error, loading, refetch } = useApiData(() => api.collectibles(who), [who?.kind, who?.name]);
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return <Loading />;
  const { holder } = data;
  return (
    <div className="box" aria-busy={loading}>
      <Search onPick={(h) => setWho({ kind: h.kind, name: h.name })} />
      <div className="trophy-head">
        <div className="box-title">{holder.name.toUpperCase()}</div>
        <span className="muted"><b>{data.have}</b> of {data.total} collected</span>
      </div>
      {holder.kind === 'league' && <p className="muted" style={{ margin: 0 }}>You're watching, so you collect from every race in the league. If you start a team, you'll start over and collect only what your team earns.</p>}
      {who && !holder.mine && <button type="button" className="tcase-link" onClick={() => setWho(null)}>Back to your collection</button>}
      {data.shelves.map((s) => (
        <section key={s.title}>
          <div className="trophy-head keepsake-head"><h2 className="section-heading">{s.title.toUpperCase()}</h2><span className="muted">{s.have} of {s.total}</span></div>
          <div className="trophy-case"><div className="trophy-shelf keepsakes">{s.items.map((i) => <Spot key={i.id} item={i} onOpen={setOpen} />)}</div></div>
        </section>
      ))}
      {open && <KeepsakeModal item={open} holder={who} onClose={() => setOpen(null)} />}
    </div>
  );
}
