import React, { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, EmptyState } from './Common';

const KIND_LABELS = { base: 'CUP SERIES', team: 'TEAM', win: 'RACE WINNER', pole: 'POLE WINNER', exh: 'EXHIBITION', mile: 'MILESTONE', mpd: 'MOST POPULAR', moment: 'MOMENT', champ: 'CHAMPION', hof: 'HALL OF FAME' };
const kindLabel = (card) => (card.series ? card.series.toUpperCase() : KIND_LABELS[card.kind]);

export const cardPrice = (v) => (v >= 100 ? `$${Math.round(v).toLocaleString()}` : `$${Number(v || 0).toFixed(2)}`);

const same = (a, b) => String(a || '').toLowerCase() === String(b || '').toLowerCase();

// Every season's set has its own background design, ten in rotation.
function SetDesign({ year, color }) {
  const checks = (size, rows, top) => {
    const out = [];
    for (let y = 0; y < rows; y += 1) for (let x = 0; x < 200 / size; x += 1) if ((x + y) % 2 === 0) out.push(<rect key={`${x}-${y}`} x={x * size} y={top + y * size} width={size} height={size} />);
    return out;
  };
  const designs = [
    <path d="M0 260 200 90v60L0 320zM0 340 200 170v26L0 366z" />,
    checks(25, 3, 205),
    <path d="M0 0h200v34L100 92 0 34zM0 56l100 58 100-58v14l-100 58L0 70z" />,
    <path d="M0 196h200v44H0zM0 250h200v12H0zM0 270h200v5H0z" />,
    <g fill="none" stroke={color}><circle cx="200" cy="0" r="130" strokeWidth="26" /><circle cx="200" cy="0" r="176" strokeWidth="9" /></g>,
    <path d="M0 0h70L20 270H0zM84 0h16L50 270H34z" />,
    <path d="M0 270V170l200-60v160zM0 150l200-60v10L0 160z" />,
    <path d="M200 0v120L80 0zM0 270V150l120 120zM200 134v14L52 0h14zM0 136v-14l148 148h-14z" />,
    [checks(20, 2, 0), <g key="b">{checks(20, 2, 230)}</g>],
    <path d="M0 40h200v10H0zM0 60h200v26H0zM0 224h200v26H0zM0 260h200v10H0z" />,
  ];
  return <svg className="tcard-design" viewBox="0 0 200 270" preserveAspectRatio="none" fill={color} aria-hidden="true">{designs[((year % 10) + 10) % 10]}</svg>;
}

function CarNumber({ car, size }) {
  const c = car.colors || {};
  // A number the color of its own outline gets the background's instead.
  const outline = same(c.border, c.text) ? c.bg : c.border;
  return <span className="tcard-number" style={{ color: c.text, WebkitTextStrokeColor: outline, fontSize: size }}>{car.number ?? '?'}</span>;
}

function CardArt({ card }) {
  const cars = card.cars?.length ? card.cars : [{ number: '', colors: { bg: '#403f47', border: '#c9a04e', text: '#c9a04e' } }];
  if (cars.length > 2 || (card.kind === 'team' && cars.length > 1)) {
    return (
      <div className={`tcard-art tcard-lineup n${cars.length}`}>
        {cars.map((car, i) => (
          <div key={i} style={{ background: car.colors?.bg }}><CarNumber car={car} size={cars.length === 2 ? '46cqw' : '34cqw'} /></div>
        ))}
      </div>
    );
  }
  if (cars.length === 2) {
    return (
      <div className="tcard-art">
        {cars.map((car, i) => <div key={i} className={`tcard-half h${i}`} style={{ background: car.colors?.bg }}><CarNumber car={car} size="42cqw" /></div>)}
      </div>
    );
  }
  const c = cars[0].colors || {};
  const digits = String(cars[0].number ?? '').length;
  return (
    <div className="tcard-art" style={{ background: c.bg }}>
      <SetDesign year={card.year} color={same(c.border, c.bg) ? c.text : c.border} />
      <CarNumber car={cars[0]} size={digits > 2 ? '46cqw' : digits > 1 ? '64cqw' : '80cqw'} />
      {card.rookie && <span className="tcard-rookie">ROOKIE</span>}
    </div>
  );
}

const fitName = (name, base) => (name.length > 16 ? { fontSize: `${((base * 16) / name.length).toFixed(1)}cqw` } : undefined);

export function CardFront({ card }) {
  return (
    <div className={`tcard ${card.kind}`}>
      <div className="tcard-stock">
        <div className="tcard-top"><span>{card.year}</span><span>{kindLabel(card)}</span></div>
        <CardArt card={card} />
        <div className="tcard-name" style={fitName(card.name, 10)}>{card.name}</div>
        <div className="tcard-sub"><span>{card.sub}</span>{card.right && <span>{card.right}</span>}</div>
      </div>
    </div>
  );
}

function CardBack({ card }) {
  return (
    <div className={`tcard ${card.kind}`}>
      <div className="tcard-stock">
        <div className="tcard-top"><span>{card.year}</span><span>{kindLabel(card)}</span></div>
        <div className="tcard-name" style={fitName(card.name, 10)}>{card.name}</div>
        <div className="tcard-sub"><span>{card.sub}</span></div>
        <dl className="tcard-lines">
          {card.back.lines.map((l) => <div key={l.label}><dt>{l.label}</dt><dd>{l.value}</dd></div>)}
        </dl>
        {card.back.text && <p className="tcard-text">{card.back.text}</p>}
      </div>
    </div>
  );
}

// The side of a card you see before it's turned over.
function CardCover({ year }) {
  return (
    <div className="tcard cover">
      <div className="tcard-stock"><div className="tcard-art"><SetDesign year={year} color="#3a3427" /><span>{year}</span></div></div>
    </div>
  );
}

function ValueChart({ history }) {
  if (!history || history.length < 2) return null;
  const top = Math.max(...history.map((h) => h.value), 1);
  const x = (i) => 6 + (i / (history.length - 1)) * 388;
  const y = (v) => 134 - (v / top) * 122;
  const points = history.map((h, i) => `${x(i).toFixed(1)},${y(h.value).toFixed(1)}`).join(' ');
  const last = history[history.length - 1];
  return (
    <figure className="tcard-chart">
      <svg viewBox="0 0 400 140" role="img" aria-label={`Value from ${cardPrice(history[0].value)} in ${history[0].year} to ${cardPrice(last.value)} in ${last.year}`}>
        <path d="M6 134H394" stroke="var(--panel-light)" />
        <polyline points={points} fill="none" stroke="var(--gold)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={x(history.length - 1)} cy={y(last.value)} r="4" fill="var(--gold)" />
      </svg>
      <figcaption className="muted"><span>{history[0].year}</span><span>{last.year}</span></figcaption>
    </figure>
  );
}

export function Overlay({ onClose, label, children, wide }) {
  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') { e.stopPropagation(); onClose(); } };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return createPortal(
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-label={label} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div className={`modal-card${wide ? ' wide' : ''}`}>
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        {children}
      </div>
    </div>, document.body);
}

/** One card up close: both sides and what it's been worth. */
export function CardModal({ id, onClose, onChanged }) {
  const { data: card, error, loading, refetch } = useApiData(() => api.tradingCard(id), [id]);
  const [flipped, setFlipped] = useState(false);
  const [asking, setAsking] = useState(false);
  const [sold, setSold] = useState(null);
  const [sellError, setSellError] = useState(null);
  const first = card?.history?.[0];
  const sell = async () => {
    // The last copy takes a second tap.
    if (card.owned === 1 && !asking) { setAsking(true); return; }
    setSellError(null);
    try {
      const r = await api.sellCard(id);
      setSold(`Sold for ${cardPrice(r.earned)}.`);
      setAsking(false);
      await refetch();
      if (onChanged) onChanged();
    } catch (err) {
      setSellError(err);
    }
  };
  return (
    <Overlay onClose={onClose} label="Trading card">
      {loading && <Loading />}
      {error && <ErrorBox error={error} onRetry={refetch} />}
      {card && (
        <div className="tcard-detail">
          <button type="button" className={`tcard-flip${flipped ? ' flipped' : ''}`} onClick={() => setFlipped(!flipped)} aria-label={flipped ? 'Show the front' : 'Show the back'}>
            <span className="tcard-side"><CardFront card={card} /></span>
            <span className="tcard-side reverse"><CardBack card={card} /></span>
          </button>
          <div className="tcard-info">
            <h2 className="tcard-price">{cardPrice(card.value)}</h2>
            <p className="muted">
              {card.legend ? 'A real NASCAR legend, from before your league began.' : first && first.year !== card.history[card.history.length - 1].year ? `Worth ${cardPrice(first.value)} when it came out in ${first.year}.` : 'Just out this season.'}
            </p>
            {!card.legend && <ValueChart history={card.history} />}
            <p>{card.owned ? `You have ${card.owned === 1 ? 'one' : card.owned}${card.got ? `, first pulled in ${card.got}` : ''}.` : sold ? "You don't have one anymore." : "You don't have this one yet."}</p>
            {sold && <p className="gold">{sold}</p>}
            {asking && <p>This is your only one. Sell it?</p>}
            <ErrorBox error={sellError} />
            <div className="cta-row">
              <button type="button" className="cta secondary" onClick={() => setFlipped(!flipped)}>{flipped ? 'SEE THE FRONT' : 'SEE THE BACK'}</button>
              {card.owned > 0 && <button type="button" className={asking ? 'cta' : 'cta secondary'} onClick={sell}>{asking ? 'YES, SELL IT' : `SELL FOR ${cardPrice(card.sell)}`}</button>}
              {asking && <button type="button" className="cta secondary" onClick={() => setAsking(false)}>KEEP IT</button>}
            </div>
          </div>
        </div>
      )}
    </Overlay>
  );
}

const PAGE = 60;

/** A wall of cards; tapping one opens it. Missing ones are blank spots. */
export function CardGrid({ cards, onChanged, small }) {
  const [open, setOpen] = useState(null);
  const [changed, setChanged] = useState(false);
  const [shown, setShown] = useState(PAGE);
  return (
    <>
      <div className={`tcard-grid${small ? ' small' : ''}`}>
        {cards.slice(0, shown).map((c) => (c.owned === 0 ? (
          <div key={c.id} className="tcard-missing"><strong>{c.name}</strong><span>{kindLabel(c)}{c.kind === 'lchamp' ? ' CHAMPION' : ''}{c.rookie ? ' ROOKIE' : ''}</span></div>
        ) : (
          <button key={c.id} type="button" className="tcard-pick" onClick={() => setOpen(c.id)} aria-label={`${c.year} ${c.name}, ${cardPrice(c.value)}`}>
            <CardFront card={c} />
            <span className="tcard-tag"><b>{cardPrice(c.value)}</b>{c.owned > 1 && <span className="muted"> ×{c.owned}</span>}</span>
          </button>
        )))}
      </div>
      {cards.length > shown && <div className="cta-row"><button type="button" className="cta secondary" onClick={() => setShown(shown + PAGE)}>SHOW MORE ({cards.length - shown})</button></div>}
      {open && <CardModal id={open} onChanged={() => setChanged(true)} onClose={() => { setOpen(null); if (changed) { setChanged(false); if (onChanged) onChanged(); } }} />}
    </>
  );
}

/** Opens packs: each pack's cards start face down, best one last. */
export function PackOpener({ index = null, onClose }) {
  const { refreshMenuState } = useGame();
  const [result, setResult] = useState(null);
  const [turned, setTurned] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [zoom, setZoom] = useState(null);

  const open = async (count, at = null) => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.openPacks(count, at);
      setResult(r);
      setTurned(count > 1 ? 99 : 0);
      refreshMenuState().catch(() => {});
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => { open(1, index); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const pack = result?.packs?.length === 1 ? result.packs[0] : null;
  const many = useMemo(() => (result && result.packs.length > 1
    ? result.packs.flatMap((p) => p.cards).sort((a, b) => b.value - a.value) : null), [result]);
  const cards = pack?.cards || [];
  const done = many || (pack && turned >= cards.length);
  const fresh = (many || cards).filter((c) => c.new).length;

  return (
    <Overlay onClose={onClose} label="Card pack" wide>
      <div className="box-title">{many ? `${result.packs.length} PACKS` : (pack?.label || 'CARD PACK').toUpperCase()}</div>
      <ErrorBox error={error} />
      {!result && !error && <Loading label="OPENING..." />}
      {result && !result.packs.length && <EmptyState>You're out of packs. You get another after the next race.</EmptyState>}
      {pack && (
        <>
          <p className="muted" style={{ marginTop: 0 }}>{done ? `${fresh} new to your collection.` : 'Tap the cards to turn them over.'}</p>
          <div className="tcard-pack">
            {cards.map((c, i) => {
              const up = i < turned;
              const special = up && i === cards.length - 1 && c.rarity >= 2;
              return (
                <button key={`${c.id}-${i}`} type="button" className={`tcard-flip${up ? '' : ' flipped'}${special ? ` special ${c.kind}` : ''}`}
                  onClick={() => (up ? setZoom(c.id) : setTurned(turned + 1))} aria-label={up ? `${c.year} ${c.name}` : 'Turn over the next card'}>
                  <span className="tcard-side"><CardFront card={c} /></span>
                  <span className="tcard-side reverse"><CardCover year={c.year} /></span>
                </button>
              );
            })}
          </div>
          {done && (
            <ul className="tcard-pulls">
              {cards.map((c, i) => <li key={i}><strong>{c.name}</strong> <span className="muted">{cardPrice(c.value)}</span>{c.new && <span className="tag">NEW</span>}</li>)}
            </ul>
          )}
        </>
      )}
      {many && (
        <>
          <p className="muted" style={{ marginTop: 0 }}>{many.length} cards, {fresh} new to your collection. Best first.</p>
          <CardGrid cards={many.map((c) => ({ ...c, owned: Math.max(1, c.owned || 1) }))} />
        </>
      )}
      {result && (
        <div className="cta-row">
          {pack && !done && <button type="button" className="cta" onClick={() => setTurned(cards.length)}>TURN THEM ALL OVER</button>}
          {done && result.left > 0 && <button type="button" className="cta" disabled={busy} onClick={() => open(1)}>OPEN ANOTHER ({result.left} LEFT)</button>}
          {done && result.left > 2 && <button type="button" className="cta secondary" disabled={busy} onClick={() => open(result.left)}>OPEN {Math.min(50, result.left)} AT ONCE</button>}
          <button type="button" className="cta secondary" onClick={onClose}>DONE</button>
        </div>
      )}
      {zoom && <CardModal id={zoom} onClose={() => setZoom(null)} />}
    </Overlay>
  );
}

/** The Trophy Case tab on a driver's or team's page. */
export function OwnedCards({ driver, team }) {
  const { data, error, loading, refetch } = useApiData(() => api.myTradingCards({ driver, team }), [driver, team]);
  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  return (
    <div>
      <div className="section-heading">TRADING CARDS</div>
      {!data?.length
        ? <EmptyState>You don't have any {driver || team} cards yet.</EmptyState>
        : <CardGrid small cards={data} onChanged={refetch} />}
    </div>
  );
}

/** Whether trading cards are on (Settings), and packs waiting. */
export function useTrophyCase() {
  const { menuState } = useGame();
  return menuState?.trophy_case || { on: true, packs: 0 };
}
