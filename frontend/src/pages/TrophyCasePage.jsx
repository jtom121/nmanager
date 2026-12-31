import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, EmptyState } from '../components/Common';
import { TrophiesPage } from '../components/Trophies';
import { CollectiblesPage } from '../components/Collectibles';
import { useNameCardModals } from '../components/useNameCardModals';
import { CardGrid, CardLinks, CardModal, LazyCard, PackOpener, SelectableCards, cardPrice, cardTitle } from '../components/TradingCards';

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
  const [season, setSeason] = useState('all');
  const [type, setType] = useState('');
  const [wanted, setWanted] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [look, setLook] = useState(null);
  const { openDriver, openTeam, openManufacturer, Modals } = useNameCardModals();
  const { prices, seasons } = data.shop;
  const price = prices[season]?.[type];
  // As many as there's money for.
  const amounts = [1, 2, 3, 4, 5, 10, 20, 50].filter((n) => n === 1 || (price && data.money >= price * n));
  const count = amounts.includes(wanted) ? wanted : amounts[amounts.length - 1];
  const seasonName = (y) => (y === 'all' ? 'Any season' : Number(y) === 0 ? 'Legends' : y);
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
      <div className="tcase-filter">
        <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Type of pack">
          <option value="">{season === 'all' ? 'Assortment (could be anything)' : 'All types'}</option>
          {data.types.filter((t) => Object.values(prices).some((p) => p[t.key])).map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
        </select>
        <select value={season} onChange={(e) => setSeason(e.target.value)} aria-label="Season">
          {['all', ...seasons].map((y) => <option key={y} value={y}>{seasonName(y)}</option>)}
        </select>
        <select value={count} onChange={(e) => setWanted(Number(e.target.value))} aria-label="How many packs">
          {amounts.map((n) => <option key={n} value={n}>{n === 1 ? '1 pack' : `${n} packs`}</option>)}
        </select>
        <button type="button" className="cta" disabled={busy || !price || data.money < price}
          onClick={() => run(() => api.buyCardPack(season === 'all' ? null : Number(season), type || null, count), (r) => onOpenPack(r.index, r.count))}>
          {price ? `BUY AND OPEN FOR ${cents(price * count)}` : 'BUY AND OPEN'}
        </button>
        {!price && type === 'track' && season !== 'all' && <span className="muted">Track cards aren't from any one season. Try any season.</span>}
        {!price && (type !== 'track' || season === 'all') && <span className="muted">There aren't enough of those cards for a pack{season === 'all' ? ' yet' : ` from ${Number(season) === 0 ? 'the Legends' : season}`}. Try {season === 'all' ? 'another type' : 'any season'}.</span>}
        {price && data.money < price && <span className="muted">You need {cents(price - data.money)} more. Sell a card from your binder to earn some.</span>}
      </div>
      <ErrorBox error={error} />
      <p className="muted" style={{ marginBottom: 0 }}>{data.shop.cards.length ? 'Cards for sale. The stock changes every few races.' : 'Sold out. New cards come in every few races.'}</p>
      <div className="tcard-grid tcase-shop">
        {data.shop.cards.map((c) => (
          <div key={c.id}>
            <button type="button" className="tcard-pick" onClick={() => setLook(c.id)} aria-label={cardTitle(c)}><LazyCard card={c} /></button>
            <CardLinks card={c} onDriver={openDriver} onTeam={openTeam} onManufacturer={openManufacturer} />
            <button type="button" className="cta secondary small" disabled={busy || data.money < c.price}
              onClick={() => run(() => api.buyCard(c.id), () => onChanged(`${cardTitle(c)} is in your binder.`))}>{c.owned ? 'BUY ANOTHER' : 'BUY'} {cardPrice(c.price)}</button>
          </div>
        ))}
      </div>
      <Modals />
      {look && <CardModal id={look} onClose={() => { setLook(null); onChanged(null); }} />}
    </div>
  );
}

// What the binder can be narrowed to besides a card's type.
const VERSIONS = {
  gold: ['Gold', (c) => c.finish === 'gold'],
  holo: ['Holographic', (c) => c.finish === 'holo'],
  auto: ['Autographs', (c) => c.finish === 'auto'],
  rookie: ['Rookies', (c) => c.rookie],
  legend: ['Legends', (c) => c.legend],
};
const ofType = (card, type) => !type || (VERSIONS[type] ? VERSIONS[type][1](card) : card.type === type);

function TypeFilter({ cards, types, value, onChange }) {
  const count = (key) => cards.filter((c) => ofType(c, key)).length;
  const option = (key, label) => { const n = count(key); return n || key === value ? <option key={key} value={key}>{label} ({n})</option> : null; };
  return (
    <select value={value} onChange={(e) => onChange(e.target.value)} aria-label="Type of card">
      <option value="">All types</option>
      <optgroup label="Types">{types.map((t) => option(t.key, t.label))}</optgroup>
      <optgroup label="Special">{Object.entries(VERSIONS).map(([k, [label]]) => option(k, label))}</optgroup>
    </select>
  );
}

function SeasonSet({ year, tick, types, onChanged }) {
  const { data, error, loading, refetch } = useApiData(() => api.tradingCardSet(year), [year, tick]);
  const [type, setType] = useState('');
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  return (
    <>
      <div className="tcase-filter"><TypeFilter cards={data.cards} types={types} value={type} onChange={setType} /></div>
      <SelectableCards gridKey={type} cards={data.cards.filter((c) => ofType(c, type)).sort((a, b) => (b.owned > 0) - (a.owned > 0))} onChanged={() => onChanged()} onSold={onChanged} />
    </>
  );
}

const SORTS = {
  value: ['Most valuable', (a, b) => b.value - a.value],
  opened: ['Newest cards', (a, b) => b.order - a.order],
  newest: ['Newest season', (a, b) => b.year - a.year || b.rarity - a.rarity],
  oldest: ['Oldest season', (a, b) => a.year - b.year || b.rarity - a.rarity],
  name: ['Name', (a, b) => a.name.localeCompare(b.name) || a.year - b.year],
};

function MyCards({ tick, types, onChanged }) {
  const { data, error, loading, refetch } = useApiData(() => api.myTradingCards({}), [tick]);
  const [query, setQuery] = useState('');
  const [sort, setSort] = useState('value');
  const [type, setType] = useState('');
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data.length) return <EmptyState>No cards yet. Open a pack to get started.</EmptyState>;
  const q = query.trim().toLowerCase();
  const cards = data.filter((c) => ofType(c, type) && (!q || [c.name, c.sub, c.driver, c.team, c.series, String(c.year), { gold: 'gold', holo: 'holographic', auto: 'autograph signed' }[c.finish], ...(c.drivers || [])].some((t) => (t || '').toLowerCase().includes(q))))
    .sort(SORTS[sort][1]);
  return (
    <>
      <div className="tcase-filter">
        <input type="text" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Driver, team, race, year, gold..." aria-label="Search your cards" />
        <TypeFilter cards={data} types={types} value={type} onChange={setType} />
        <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort by">
          {Object.entries(SORTS).map(([k, [label]]) => <option key={k} value={k}>{label}</option>)}
        </select>
      </div>
      {cards.length ? null : <EmptyState>None of your cards match.</EmptyState>}
      <SelectableCards gridKey={`${q}-${sort}-${type}`} cards={cards} onChanged={() => onChanged()} onSold={onChanged} />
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
              <b>{next.any ? 'Any year' : next.year || 'Legends'}</b><span>{data.packs.length > 1 ? `${data.packs.length} PACKS` : '1 PACK'}</span>
            </button>
            <div>
              <p style={{ marginTop: 0 }}><strong>{next.label}</strong>{next.big ? <span className="muted">, with better odds of something special</span> : null}</p>
              <div className="cta-row" style={{ marginTop: 0 }}>
                <button type="button" className="cta" onClick={() => setOpening({ index: null })}>OPEN A PACK</button>
                {data.packs.length > 1 && <button type="button" className="cta secondary" onClick={() => setOpening({ index: null, all: data.packs.length })}>OPEN ALL {data.packs.length}</button>}
              </div>
            </div>
          </div>
        ) : <p className="muted">No packs waiting. You get one after every race and exhibition, including the ones you skip ahead through. Every season ends with a Legends pack.</p>}
        {data.pick && <FreePick pick={data.pick} onPicked={refresh} />}
        {note && <p className="gold">{note}</p>}
      </div>
      <Shop data={data} onChanged={refresh} onOpenPack={(index, count) => setOpening({ index, count })} />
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
        {view === 'mine' ? <MyCards tick={tick} types={data.types} onChanged={(message) => refresh(message)} /> : (
          <>
            <div className="tcase-filter">
              <select value={shownYear} onChange={(e) => setYear(Number(e.target.value))} aria-label="Season">
                {data.sets.map((s) => <option key={s.year} value={s.year}>{s.year < 0 ? 'Tracks' : s.year || 'Legends'} ({s.owned} of {s.total})</option>)}
              </select>
              {set && <progress max={set.total} value={Math.min(set.owned, set.total)} aria-label={`${set.owned} of ${set.total} cards`} />}
            </div>
            <SeasonSet key={shownYear} year={shownYear} tick={tick} types={data.types} onChanged={(message) => refresh(message)} />
          </>
        )}
      </div>
      {opening && <PackOpener index={opening.index} count={opening.count} all={opening.all} onClose={() => { setOpening(null); refresh(); }} />}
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
