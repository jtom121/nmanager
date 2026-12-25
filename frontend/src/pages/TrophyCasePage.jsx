import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import { TrophiesPage } from '../components/Trophies';
import { CollectiblesPage } from '../components/Collectibles';
import { useNameCardModals } from '../components/useNameCardModals';
import { CardFront, CardGrid, CardLinks, CardModal, PackOpener, SelectableCards, cardPrice } from '../components/TradingCards';

function FreePick({ pick, onPicked }) {
  const [id, setId] = useState('');
  const groups = [...new Set(pick.options.map((o) => o.series))];
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const take = async () => {
    setBusy(true);
    setError(null);
    try {
      const card = await api.pickTradingCard(id);
      await onPicked(`${card.name}'s ${pick.year} card is in your binder.`);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="tcase-pick">
      <p><strong>Your {pick.year} pick:</strong> choose any driver's {pick.year} card to keep, from Cup or the series below.</p>
      <div className="cta-row">
        <select value={id} onChange={(e) => setId(e.target.value)} aria-label="Driver">
          <option value="">Pick a driver</option>
          {groups.map((g) => (
            <optgroup key={g} label={g}>{pick.options.filter((o) => o.series === g).map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</optgroup>
          ))}
        </select>
        <button type="button" className="cta" disabled={!id || busy} onClick={take}>TAKE THE CARD</button>
      </div>
      <ErrorBox error={error} />
    </div>
  );
}

const cents = (n) => `$${Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

function Shop({ data, onChanged, onOpenPack }) {
  const [year, setYear] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [look, setLook] = useState(null);
  const { openDriver, openTeam, openManufacturer, Modals } = useNameCardModals();
  const packs = data.shop.packs;
  const pack = packs.find((p) => p.year === year) || packs[0];
  const run = async (fn, done) => {
    setBusy(true);
    setError(null);
    try {
      await done(await fn());
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title">SHOP</div>
        <div className="tcase-money"><span className="muted">Card money</span> <b>{cents(data.money)}</b></div>
      </div>
      {data.duplicates > 0 && (
        <p>
          You have {data.duplicates} duplicate{data.duplicates === 1 ? '' : 's'}.{' '}
          <button type="button" className="tcase-link" disabled={busy} onClick={() => run(api.sellDuplicateCards, (r) => onChanged(`Sold ${r.sold} duplicate${r.sold === 1 ? '' : 's'} for ${cents(r.earned)}.`))}>
            {data.duplicates === 1 ? 'Sell it' : 'Sell them all'} for {cents(data.duplicates_worth)}
          </button>
        </p>
      )}
      {pack && (
        <div className="tcase-filter">
          <select value={pack.year} onChange={(e) => setYear(Number(e.target.value))} aria-label="Pack season">
            {packs.map((p) => <option key={p.year} value={p.year}>{p.year || 'Legends'} pack, ${p.price.toLocaleString()}</option>)}
          </select>
          <button type="button" className="cta" disabled={busy || data.money < pack.price} onClick={() => run(() => api.buyCardPack(pack.year), (r) => onOpenPack(r.index))}>BUY AND OPEN</button>
          {data.money < pack.price && <span className="muted">You need {cents(pack.price - data.money)} more. Sell a card from your binder to earn some.</span>}
        </div>
      )}
      <ErrorBox error={error} />
      <p className="muted" style={{ marginBottom: 0 }}>{data.shop.cards.length ? 'Cards for sale. The stock changes every few races.' : 'Sold out. New cards come in every few races.'}</p>
      <div className="tcard-grid tcase-shop">
        {data.shop.cards.map((c) => (
          <div key={c.id}>
            <button type="button" className="tcard-pick" onClick={() => setLook(c.id)} aria-label={`${c.year} ${c.name}`}><CardFront card={c} /></button>
            <CardLinks card={c} onDriver={openDriver} onTeam={openTeam} onManufacturer={openManufacturer} />
            <button type="button" className="cta secondary small" disabled={busy || data.money < c.price}
              onClick={() => run(() => api.buyCard(c.id), () => onChanged(`${c.year} ${c.name} is in your binder.`))}>{c.owned ? 'BUY ANOTHER' : 'BUY'} {cardPrice(c.price)}</button>
          </div>
        ))}
      </div>
      <Modals />
      {look && <CardModal id={look} onClose={() => { setLook(null); onChanged(null); }} />}
    </div>
  );
}

function SeasonSet({ year, tick, onChanged }) {
  const { data, error, loading, refetch } = useApiData(() => api.tradingCardSet(year), [year, tick]);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  return <SelectableCards cards={[...data.cards].sort((a, b) => (b.owned > 0) - (a.owned > 0))} onChanged={() => onChanged()} onSold={onChanged} />;
}

const SORTS = {
  value: ['Most valuable', (a, b) => b.value - a.value],
  newest: ['Newest season', (a, b) => b.year - a.year || b.rarity - a.rarity],
  oldest: ['Oldest season', (a, b) => a.year - b.year || b.rarity - a.rarity],
  name: ['Name', (a, b) => a.name.localeCompare(b.name) || a.year - b.year],
};

function MyCards({ tick, onChanged }) {
  const { data, error, loading, refetch } = useApiData(() => api.myTradingCards({}), [tick]);
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState('value');
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data.length) return <EmptyState>No cards yet. Open a pack to get started.</EmptyState>;
  const q = query.trim().toLowerCase();
  const cards = data.filter((c) => !q || [c.name, c.sub, c.driver, c.team, c.series, String(c.year), { gold: 'gold', holo: 'holographic', auto: 'autograph signed' }[c.finish], ...(c.drivers || [])].some((t) => (t || '').toLowerCase().includes(q)))
    .sort(SORTS[sort][1]);
  return (
    <>
      <div className="tcase-filter">
        <input type="text" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Driver, team, race, year, gold..." aria-label="Search your cards" />
        <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort by">
          {Object.entries(SORTS).map(([k, [label]]) => <option key={k} value={k}>{label}</option>)}
        </select>
      </div>
      {cards.length ? null : <EmptyState>None of your cards match.</EmptyState>}
      <SelectableCards gridKey={`${q}-${sort}`} cards={cards} onChanged={() => onChanged()} onSold={onChanged} />
    </>
  );
}

function TradingCardsPage() {
  const { refreshMenuState } = useGame();
  const { data, error, loading, refetch } = useApiData(() => api.trophyCase(), []);
  const [opening, setOpening] = useState(null); // {index} of the pack being opened
  const [view, setView] = useState('mine');
  const [year, setYear] = useState(null);
  const [tick, setTick] = useState(0);
  const [note, setNote] = useState(null);
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data.on) {
    return <div className="box"><div className="box-title">TRADING CARDS</div><p>Trading cards are turned off. Your collection is safe, and you can turn them back on in <Link to="/settings">Settings</Link>.</p></div>;
  }
  const refresh = async (message = null) => { setNote(message); await refetch(); setTick((t) => t + 1); refreshMenuState().catch(() => {}); };
  const next = data.packs[0];
  const shownYear = year ?? data.sets.find((s) => s.owned)?.year ?? data.sets[0]?.year;
  const set = data.sets.find((s) => s.year === shownYear);
  return (
    <>
      <div className="box">
        <div className="box-title">PACKS</div>
        {next ? (
          <div className="tcase-packs">
            <button type="button" className="tcase-pack" onClick={() => setOpening({ index: null })} aria-label={`Open the ${next.label}`}>
              <b>{next.year || 'Legends'}</b><span>{data.packs.length > 1 ? `${data.packs.length} PACKS` : '1 PACK'}</span>
            </button>
            <div>
              <p style={{ marginTop: 0 }}><strong>{next.label}</strong>{next.big ? <span className="muted">, with better odds of something special</span> : null}</p>
              <div className="cta-row" style={{ marginTop: 0 }}>
                <button type="button" className="cta" onClick={() => setOpening({ index: null })}>OPEN A PACK</button>
                {data.packs.length > 1 && <button type="button" className="cta secondary" onClick={() => setOpening({ index: null, all: data.packs.length })}>OPEN ALL {data.packs.length}</button>}
              </div>
            </div>
          </div>
        ) : <p className="muted">No packs waiting. You get one after every race, including the ones you skip ahead through. Every season ends with a Legends pack.</p>}
        {data.pick && <FreePick pick={data.pick} onPicked={refresh} />}
        {note && <p className="gold">{note}</p>}
      </div>
      <Shop data={data} onChanged={refresh} onOpenPack={(index) => setOpening({ index })} />
      <div className="box">
        <div className="box-title-row">
          <div className="box-title">BINDER</div>
          <div className="year-sort">
            <button type="button" className={`year-sort-btn${view === 'mine' ? ' active' : ''}`} onClick={() => setView('mine')}>My cards</button>
            <button type="button" className={`year-sort-btn${view === 'sets' ? ' active' : ''}`} onClick={() => setView('sets')}>By season</button>
          </div>
        </div>
        <p className="muted" style={{ marginTop: 0 }}>
          {data.cards.toLocaleString()} different card{data.cards === 1 ? '' : 's'}, worth {cardPrice(data.value)}
          {note && <span className="gold"> · {note}</span>}
        </p>
        {view === 'mine' ? <MyCards tick={tick} onChanged={(message) => refresh(message)} /> : (
          <>
            <div className="tcase-filter">
              <select value={shownYear} onChange={(e) => setYear(Number(e.target.value))} aria-label="Season">
                {data.sets.map((s) => <option key={s.year} value={s.year}>{s.year || 'Legends'} ({s.owned} of {s.total})</option>)}
              </select>
              {set && <progress max={set.total} value={Math.min(set.owned, set.total)} aria-label={`${set.owned} of ${set.total} cards`} />}
            </div>
            <SeasonSet key={shownYear} year={shownYear} tick={tick} onChanged={(message) => refresh(message)} />
          </>
        )}
      </div>
      {opening && <PackOpener index={opening.index} all={opening.all} onClose={() => { setOpening(null); refresh(); }} />}
    </>
  );
}

const PAGES = ['Trading Cards', 'Trophies', 'Collectibles'];

export default function TrophyCasePage() {
  const [page, setPage] = useState(PAGES[0]);
  return (
    <div>
      <div className="nav-row">
        {PAGES.map((p) => <button key={p} type="button" className={`nav-btn${page === p ? ' active' : ''}`} onClick={() => setPage(p)}>{p}</button>)}
      </div>
      {page === 'Trading Cards' ? <TradingCardsPage /> : page === 'Trophies' ? <TrophiesPage /> : <CollectiblesPage />}
    </div>
  );
}
