import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { useGame } from '../GameContext';
import { Loading, ErrorBox, EmptyState } from './Common';
import { useNameCardModals } from './useNameCardModals';
import { alike, cleanColors } from '../carColors';
import { SetDesign } from './cardDesigns';
import { Trophy } from './TrophyDrawing';
import { TrackOutline } from './TrackOutline';
import { dressTrophies } from './trophyArt';
import HOME_SHAPES from './homeShapes.json';
import flags from '../flags/flags.webp';

const KIND_LABELS = { base: 'CUP SERIES', team: 'TEAM', win: 'RACE WINNER', pole: 'POLE WINNER', exh: 'EXHIBITION', mile: 'MILESTONE', mpd: 'MOST POPULAR', moment: 'MOMENT', champ: 'CHAMPION', hof: 'HALL OF FAME',
  jewels: 'CROWN JEWELS', maker: 'MANUFACTURER', throw: 'THROWBACK', prospect: 'TOP PROSPECT', home: 'HOMETOWN', fam: 'FAMILY TIES', final: 'FINAL SEASON',
  king: 'TRACK KING', record: 'RECORD BREAKER', rivals: 'RIVALS', upset: 'UPSET', dynasty: 'DYNASTY', journey: 'CAREER JOURNEY', paint: 'PAINT SCHEME', patriot: 'PATRIOTIC',
  college: 'COLLEGE STAR', breakout: 'BREAKOUT SEASON', comeback: 'COMEBACK SEASON', track: 'TRACK', chief: 'CREW CHIEF' };
const kindLabel = (card) => (card.series ? card.series.toUpperCase() : KIND_LABELS[card.kind]);

export const cardPrice = (v) => (v >= 100 ? `$${Math.round(v).toLocaleString()}` : `$${Number(v || 0).toFixed(2)}`);

const same = (a, b) => String(a || '').toLowerCase() === String(b || '').toLowerCase();

// Where each digit's ink sits in Inter Tight's extra bold italic, in em:
// [width, left edge, right edge]. A 1 or a 7 leans well to one side of its
// own space, so a number is centered by its ink instead.
const DIGITS = [[0.681, 0.038, 0.671], [0.417, 0.065, 0.452], [0.61, -0.006, 0.613], [0.639, 0.02, 0.625], [0.662, 0.005, 0.634],
  [0.633, 0.03, 0.633], [0.649, 0.038, 0.648], [0.563, 0.024, 0.621], [0.654, 0.018, 0.64], [0.649, 0.031, 0.642]];
const TRACKING = -0.05;   // (.tcard-number's letter-spacing)
function inkShift(number) {
  const digits = String(number).split('').map((d) => DIGITS[d]);
  if (!digits.length || digits.some((d) => !d)) return 0;
  const width = digits.reduce((w, d) => w + d[0] + TRACKING, 0);
  const last = digits[digits.length - 1];
  const right = width - TRACKING - last[0] + last[2];
  return width / 2 - (digits[0][1] + right) / 2;
}

function CarNumber({ car, size }) {
  const c = cleanColors(car.colors) || {};
  // A number the color of its own outline gets the background's instead.
  const outline = same(c.border, c.text) ? c.bg : c.border;
  return <span className="tcard-number" style={{ color: c.text, WebkitTextStrokeColor: outline, fontSize: size, transform: `translateX(${inkShift(car.number ?? '').toFixed(3)}em)` }}>{car.number ?? '?'}</span>;
}

// Marker ink: rough edges and a few dry streaks.
function MarkerFilter() {
  return (
    <svg width="0" height="0" style={{ position: 'absolute' }} aria-hidden="true">
      <filter id="tcard-marker" x="-5%" y="-20%" width="110%" height="140%">
        <feTurbulence type="fractalNoise" baseFrequency=".55" numOctaves="2" seed="4" result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale="1.2" result="d" />
        <feTurbulence type="fractalNoise" baseFrequency=".012 .32" numOctaves="2" seed="9" result="s" />
        <feColorMatrix in="s" type="matrix" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 -0.55 1.18" result="a" />
        <feComposite in="d" in2="a" operator="in" />
      </filter>
    </svg>
  );
}

// Thin pens get thicker, so they all look like the same marker.
const PEN = { 'mr-dafoe': 0, yellowtail: 0.004, 'homemade-apple': 0.022, 'zhi-mang-xing': 0.01, 'ma-shan-zheng': 0, 'liu-jian-mao-cao': 0.012, 'yuji-boku': 0.01, 'zen-kurenaido': 0.03,
  'nanum-pen-script': 0.02, 'nanum-brush-script': 0, kalam: 0.015, amita: 0.01, 'aref-ruqaa': 0.02, 'gveret-levin': 0.02, mynerve: 0.025, mansalva: 0.015, 'marck-script': 0.025, 'bad-script': 0.035 };
let ruler = null;

/** The white strip across the bottom of a signed card. */
function Signature({ sig }) {
  const ref = useRef(null);
  const family = `Sign ${sig.font}`;
  useLayoutEffect(() => {
    let live = true;
    const fit = () => {
      const box = ref.current;
      if (!live || !box) return;
      ruler = ruler || document.createElement('canvas').getContext('2d');
      ruler.font = `100px "${family}"`;
      const m = ruler.measureText(sig.text);
      const width = m.actualBoundingBoxLeft + m.actualBoundingBoxRight;
      const height = m.actualBoundingBoxAscent + m.actualBoundingBoxDescent;
      if (!width || !height) return;
      // In parts of the card's width, so it holds at any size.
      const size = Math.min(80 / width, 21 / height);
      const middle = (m.fontBoundingBoxAscent - m.fontBoundingBoxDescent - m.actualBoundingBoxAscent + m.actualBoundingBoxDescent) / 2;
      box.style.fontSize = `${(100 * size).toFixed(2)}cqw`;
      box.style.top = `${(-middle * size).toFixed(2)}cqw`;
      box.style.visibility = 'visible';
    };
    document.fonts.load(`40px "${family}"`, sig.text).then(fit, fit);
    return () => { live = false; };
  }, [sig.text, family]);
  return (
    <>
      <MarkerFilter />
      <span className="tcard-strip" />
      <span className={`tcard-sign ${sig.ink}`} style={{ transform: `rotate(${sig.tilt}deg)` }}>
        <b ref={ref} dir="auto" style={{ fontFamily: `"${family}"`, WebkitTextStroke: `${PEN[sig.font] ?? 0.034}em currentColor`, visibility: 'hidden' }}>{sig.text}</b>
      </span>
    </>
  );
}

const lightColor = (hex) => {
  const n = parseInt(String(hex || '#333333').slice(1), 16);
  return ((n >> 16) * 299 + ((n >> 8) & 255) * 587 + (n & 255) * 114) / 1000 > 150;
};

function MakerArt({ card }) {
  const { color, wins, races } = card.maker;
  return (
    <div className="tcard-art tcard-maker" style={{ background: color, color: lightColor(color) ? '#17161c' : '#fff' }}>
      <SetDesign year={card.year} kind="maker" color={lightColor(color) ? 'rgba(0,0,0,0.1)' : 'rgba(255,255,255,0.13)'} />
      <strong style={{ fontSize: `${Math.min(19, 122 / card.name.length)}cqw` }}>{card.name.toUpperCase()}</strong>
      <em>{wins}</em>
      <small>WIN{wins === 1 ? '' : 'S'} IN {races} RACE{races === 1 ? '' : 'S'}</small>
    </div>
  );
}

// The countries in flags.webp, left to right, ten to a row.
const FLAGS = "USA|Argentina|Australia|Austria|Bahrain|Belgium|Brazil|Canada|Chile|China|Colombia|Costa Rica|Croatia|Cuba|Czechia|Denmark|Dominican Republic|Egypt|England|Estonia|Finland|France|Germany|Greece|Guatemala|Hungary|Iceland|India|Indonesia|Ireland|Israel|Italy|Jamaica|Japan|Kenya|Latvia|Lithuania|Luxembourg|Malaysia|Mexico|Monaco|Morocco|Netherlands|New Zealand|Nigeria|Northern Ireland|Norway|Panama|Peru|Philippines|Poland|Portugal|Puerto Rico|Qatar|Romania|Russia|Saudi Arabia|Scotland|Serbia|Singapore|Slovakia|Slovenia|South Africa|South Korea|Spain|Sweden|Switzerland|Taiwan|Thailand|Turkey|UAE|Ukraine|Uruguay|Venezuela|Vietnam|Wales".split('|');

function Flag({ place }) {
  const country = place.endsWith(', USA') ? 'USA' : place;
  const i = FLAGS.indexOf(country);
  if (i < 0) return null;
  const rows = Math.ceil(FLAGS.length / 10);
  return <span className="tcard-flag" role="img" aria-label={`Flag of ${country}`} style={{ backgroundImage: `url(${flags})`, backgroundSize: `1000% ${rows * 100}%`, backgroundPosition: `${((i % 10) / 9) * 100}% ${(Math.floor(i / 10) / (rows - 1)) * 100}%` }} />;
}

function HomeArt({ card }) {
  return (
    <div className="tcard-art tcard-home">
      <svg viewBox="0 0 200 160" aria-hidden="true">{HOME_SHAPES[card.place] ? <path d={HOME_SHAPES[card.place]} /> : <text x="100" y="95" textAnchor="middle">{card.name}</text>}</svg>
      <ol>
        {card.rows.map((r) => ({ ...r, colors: cleanColors(r.colors) })).map((r) => (
          <li key={r.driver}>
            <u style={{ background: r.colors?.bg, borderColor: r.colors?.border, color: r.colors?.text }}>{r.number}</u>
            <span>{r.driver}</span><b>{r.wins}</b>
          </li>
        ))}
      </ol>
    </div>
  );
}

// Several cars with a label under each: crown jewels, titles, a career.
function LabeledCars({ card }) {
  const n = card.cars.length;
  const columns = n <= 2 ? 1 : n <= 4 ? 2 : 3;
  const rows = Math.ceil(n / columns);
  const spare = columns * rows - n;
  return (
    <div className="tcard-art tcard-labeled" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))`, gridTemplateRows: `repeat(${rows}, minmax(0, 1fr))` }}>
      {card.cars.map((car, i) => (
        <div key={i} style={{ background: car.colors?.bg, gridColumn: i === n - 1 && spare ? `span ${spare + 1}` : undefined }}>
          <CarNumber car={car} size={`${columns === 3 ? Math.min(20, 70 / rows) : columns === 2 ? 32 : 40}cqw`} />
          <b>{String(car.label || '').split('|').map((t) => <span key={t}>{t}</span>)}</b>
        </div>
      ))}
      {card.kind === 'jewels' && n > 2 && (
        <svg className="tcard-gem" viewBox="0 0 60 60" aria-hidden="true">
          <path d="M14 10h32l12 16-28 30L2 26z" fill="#fff" stroke="#1b1712" strokeWidth="3" strokeLinejoin="round" />
          <path d="M2 26h56M14 10l8 16 8 30 8-30 8-16M22 26l8-16 8 16" fill="none" stroke="#1b1712" strokeWidth="2" strokeLinejoin="round" />
        </svg>
      )}
    </div>
  );
}

// The trophy he won, the same one it has in the Trophy Case, beside his name.
function WonTrophy({ card }) {
  const { others, ...mine } = card.trophy;
  const race = { id: mine.race, ...mine };
  dressTrophies([race, ...others.map((name) => ({ id: name, race: name, track: mine.track }))]);
  return <span className="tcard-won"><Trophy race={race} /></span>;
}

// On a crew chief's card, in the corner beside his driver's number.
function Headset() {
  return (
    <svg className="tcard-headset" viewBox="0 0 64 64" aria-hidden="true">
      <g stroke="#0f1a1f" strokeLinejoin="round" strokeLinecap="round">
        <path d="M12 36V30a20 20 0 0 1 40 0v6" fill="none" strokeWidth="10" />
        <path d="M12 36V30a20 20 0 0 1 40 0v6" fill="none" stroke="#e9eef0" strokeWidth="4.5" />
        <path d="M50 46c0 8-6 11-15 11" fill="none" strokeWidth="7" />
        <path d="M50 46c0 8-6 11-15 11" fill="none" stroke="#e9eef0" strokeWidth="2.6" />
        <rect x="5" y="31" width="14" height="19" rx="6" fill="#2f4c57" strokeWidth="3" />
        <rect x="45" y="31" width="14" height="19" rx="6" fill="#2f4c57" strokeWidth="3" />
        <rect x="26" y="52.5" width="12" height="8" rx="4" fill="#d94a3a" strokeWidth="3" />
      </g>
    </svg>
  );
}

function CardArt({ card }) {
  if (card.track) return <div className="tcard-art tcard-track"><TrackOutline outline={card.track.outline} /></div>;
  if (card.maker) return <MakerArt card={card} />;
  if (card.rows) return <HomeArt card={card} />;
  if (card.cars?.some((c) => c.label)) return <LabeledCars card={card} />;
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
        {card.kind === 'rivals' && <span className="tcard-vs">VS</span>}
      </div>
    );
  }
  const c = cleanColors(cars[0].colors) || {};
  const digits = String(cars[0].number ?? '').length;
  return (
    <div className="tcard-art" style={{ background: c.bg }}>
      <SetDesign year={card.year} kind={card.kind} name={card.name} faint={card.kind === 'patriot' && same(c.text, c.border)} color={alike(c.border, c.bg, 20) ? c.text : c.border} />
      <CarNumber car={cars[0]} size={card.signature ? (digits > 2 ? '40cqw' : '56cqw') : digits > 2 ? '46cqw' : digits > 1 ? '64cqw' : '80cqw'} />
      {card.rookie && <span className="tcard-rookie">ROOKIE</span>}
      {card.badge && <span className="tcard-badge">{card.badge}</span>}
      {card.kind === 'chief' && <Headset />}
      {card.signature && <Signature sig={card.signature} />}
    </div>
  );
}

const fitName = (name, base) => (name.length > 16 ? { fontSize: `${((base * 16) / name.length).toFixed(1)}cqw` } : undefined);

export function CardFront({ card }) {
  return (
    <div className={cardClass(card)}>
      <div className="tcard-stock">
        <div className="tcard-top"><span>{topLeft(card)}</span><span>{topLabel(card)}</span></div>
        <CardArt card={card} />
        <div className={card.trophy ? 'tcard-foot' : undefined}>
          <div className="tcard-name" style={fitName(card.name, card.place ? 8 : 10)}>{card.name}{card.place && <Flag place={card.place} />}</div>
          <div className="tcard-sub"><span>{card.sub}</span>{card.right && <span>{card.right}</span>}</div>
          {card.trophy && <WonTrophy card={card} />}
        </div>
      </div>
    </div>
  );
}

/** A card in a grid: only drawn while it's on (or close to) the screen, so
 *  a binder with thousands in it never has more than a few to hold in memory. */
export function LazyCard({ card }) {
  const box = useRef(null);
  const [near, setNear] = useState(false);
  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') { setNear(true); return undefined; }
    const watch = new IntersectionObserver((entries) => setNear(entries[entries.length - 1].isIntersecting), { rootMargin: '400px 0px' });
    watch.observe(box.current);
    return () => watch.disconnect();
  }, []);
  return <span ref={box} className="tcard-spot">{near && <CardFront card={card} />}</span>;
}

const cardClass = (card) => `tcard ${card.kind}${card.track ? ` on-${card.track.type}` : ''}${card.finish ? ` finish-${card.finish}` : ''}`;
const FINISH_NAMES = { gold: 'GOLD', holo: 'HOLOGRAPHIC', auto: 'AUTOGRAPH' };

/** What's printed at the top right: the kind of card, or its number out of how many. */
const topLabel = (card) => (card.finish === 'auto' ? 'AUTOGRAPH' : card.serial ? <>{kindLabel(card)} <i>{card.serial}</i></> : kindLabel(card));

// (a track's card isn't from any year)
const topLeft = (card) => card.year ?? card.track?.label?.toUpperCase();
export const cardTitle = (card) => (card.year ? `${card.year} ${card.name}` : card.name);

function CardBack({ card }) {
  const place = card.back.collection;   // (which of its collection's cards this is)
  return (
    <div className={cardClass(card)}>
      <div className="tcard-stock">
        <div className="tcard-top"><span>{topLeft(card)}</span><span>{topLabel(card)}{place && place.number && <small>{place.number} of {place.total}</small>}</span></div>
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
function CardCover({ year }) {   // (a pack can mix seasons)
  return (
    <div className="tcard cover">
      <div className="tcard-stock"><div className="tcard-art"><SetDesign year={year || 0} color="#3a3427" /><span>{year || 'NM'}</span></div></div>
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
              {card.finish === 'auto' ? 'Signed. ' : card.serial ? `Number ${card.serial.replace('/', ' of ')} ${card.finish === 'gold' ? 'gold' : 'holographic'} copies. ` : ''}
              {card.legend ? 'A real NASCAR legend, from before your league began.' : first && first.year !== card.history[card.history.length - 1].year ? `Worth ${cardPrice(first.value)} when it came out in ${first.year}.` : card.kind === 'track' ? '' : 'Just out this season.'}
            </p>
            {!card.legend && <ValueChart history={card.history} />}
            <p>{card.owned ? `You have ${card.owned === 1 ? 'one' : card.owned}${card.got ? `, first pulled in ${card.got}` : ''}.` : sold ? "You don't have one anymore." : "You don't have this one yet."}</p>
            {sold && <p className="gold">{sold}</p>}
            {asking && <p>This is your only one, so it sells for 75% of its value. Extras sell for all of it. Sell it for {cardPrice(card.sell)}?</p>}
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

/** Who's on a card, each opening his (or the team's) page. */
export function CardLinks({ card, onDriver, onTeam, onManufacturer }) {
  if (!card.links?.length) return null;
  return (
    <div className="tcard-links">
      {card.links.map((l, i) => (
        <React.Fragment key={`${l.kind}-${l.name}`}>
          {i > 0 && ', '}
          {l.page ? <button type="button" onClick={() => ({ team: onTeam, manufacturer: onManufacturer }[l.kind] || onDriver)(l.name)}>{l.name}</button> : <span>{l.name}</span>}
        </React.Fragment>
      ))}
    </div>
  );
}

/** A wall of cards; tapping one opens it. Missing ones are blank spots.
 *  With `picking` ({id: copies}) each has a bubble to pick it, and once one
 *  is picked, tapping anywhere on a card picks it too. */
export function CardGrid({ cards, onChanged, small, picking = null, onPick }) {
  const [open, setOpen] = useState(null);
  const [changed, setChanged] = useState(false);
  const [shown, setShown] = useState(PAGE);
  const { openDriver, openTeam, openManufacturer, Modals } = useNameCardModals();
  const some = picking && Object.keys(picking).length > 0;
  const tag = (c) => <><b>{cardPrice(c.value)}</b>{c.owned > 1 && <span className="muted"> ×{c.owned}</span>}</>;
  const toggle = (c) => onPick(c, picking[c.id] ? 0 : 1);
  return (
    <>
      <div className={`tcard-grid${small ? ' small' : ''}`}>
        {cards.slice(0, shown).map((c) => (c.owned === 0 ? (
          <div key={c.id} className="tcard-missing"><strong>{c.name}</strong><span>{kindLabel(c)}{c.kind === 'lchamp' ? ' CHAMPION' : ''}{c.rookie ? ' ROOKIE' : ''}</span></div>
        ) : (
          <div key={c.id} className={picking ? `tcard-choice${some ? ' some' : ''}${picking[c.id] ? ' picked' : ''}` : undefined}>
            <button type="button" className="tcard-pick" onClick={() => (some ? toggle(c) : setOpen(c.id))}
              aria-pressed={some ? !!picking[c.id] : undefined} aria-label={`${cardTitle(c)}, ${cardPrice(c.value)}`}>
              <span className="tcard-face"><LazyCard card={c} /></span>
              {!picking && <span className="tcard-tag">{tag(c)}</span>}
            </button>
            {picking && <button type="button" className="tcard-check" onClick={() => toggle(c)} aria-pressed={!!picking[c.id]} aria-label={`Select ${cardTitle(c)}`}><i>{picking[c.id] ? '✓' : ''}</i><span>{tag(c)}</span></button>}
            {picking && picking[c.id] > 0 && c.owned > 1 && (
              <div className="tcard-copies">
                <button type="button" disabled={picking[c.id] <= 1} onClick={() => onPick(c, picking[c.id] - 1)} aria-label="Sell one fewer">−</button>
                <span>{picking[c.id]} of {c.owned}</span>
                <button type="button" disabled={picking[c.id] >= c.owned} onClick={() => onPick(c, picking[c.id] + 1)} aria-label="Sell one more">+</button>
              </div>
            )}
            {!small && <CardLinks card={c} onDriver={openDriver} onTeam={openTeam} onManufacturer={openManufacturer} />}
          </div>
        )))}
      </div>
      <Modals />
      {cards.length > shown && <div className="cta-row"><button type="button" className="cta secondary" onClick={() => setShown(shown + PAGE)}>SHOW MORE ({cards.length - shown})</button></div>}
      {open && <CardModal id={open} onChanged={() => setChanged(true)} onClose={() => { setOpen(null); if (changed) { setChanged(false); if (onChanged) onChanged(); } }} />}
    </>
  );
}

// What `count` copies of a card sell for: full value for extras, less for
// the last one.
const sellsFor = (card, count) => {
  const [extra, last] = card.sells || [0, 0];
  return count >= card.owned ? extra * (count - 1) + last : extra * count;
};

/**
 * The binder's cards, each with a bubble to pick it: pick any number of
 * them, then sell the lot. `cards` is what's showing (a search narrows it);
 * cards picked before the search changed stay picked. `onSold(message)`.
 */
export function SelectableCards({ cards, gridKey, onChanged, onSold }) {
  const [picked, setPicked] = useState({});   // {id: {card, count}}
  const [sold, setSold] = useState(null);   // (said down here too, for a moment, where the user is)
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const owned = cards.filter((c) => c.owned > 0);
  const list = Object.values(picked);
  const copies = list.reduce((n, p) => n + p.count, 0);
  const total = list.reduce((n, p) => n + sellsFor(p.card, p.count), 0);
  const lastOnes = list.filter((p) => p.count >= p.card.owned).length;
  const pick = (card, count) => setPicked((prev) => {
    const next = { ...prev };
    if (count > 0) next[card.id] = { card, count }; else delete next[card.id];
    return next;
  });
  const pickAll = () => setPicked((prev) => ({ ...Object.fromEntries(owned.map((c) => [c.id, { card: c, count: c.owned }])), ...prev }));
  const stop = () => { setPicked({}); setAsking(false); setError(null); };
  useEffect(() => {
    if (!sold) return undefined;
    const timer = setTimeout(() => setSold(null), 5000);
    return () => clearTimeout(timer);
  }, [sold]);
  const sell = async () => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.sellCards(list.map((p) => ({ id: p.card.id, count: p.count })));
      const message = `Sold ${r.sold} card${r.sold === 1 ? '' : 's'} for $${r.earned.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}.`;
      stop();
      setSold(message);
      await onSold(message);
    } catch (err) {
      setError(err);
      setAsking(false);
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <CardGrid key={gridKey} cards={cards} onChanged={onChanged} picking={Object.fromEntries(list.map((p) => [p.card.id, p.count]))} onPick={pick} />
      {!copies && sold && <div className="tcase-select" role="status"><b className="gold">{sold}</b></div>}
      {copies > 0 && (
        <div className="tcase-select" role="region" aria-label="Cards to sell">
          <div><b>{copies}</b> selected, <b className="gold">{cardPrice(total)}</b></div>
          <div className="cta-row" style={{ margin: 0 }}>
            <button type="button" className="cta" onClick={() => setAsking(true)}>SELL</button>
            <button type="button" className="cta secondary" onClick={pickAll}>SELECT ALL {owned.length}</button>
            <button type="button" className="cta secondary" onClick={stop}>CLEAR</button>
          </div>
          <ErrorBox error={error} />
        </div>
      )}
      {asking && (
        <div className="modal-overlay" onClick={(e) => { if (e.target === e.currentTarget && !busy) setAsking(false); }}>
          <div className="modal-card" style={{ maxWidth: '24rem' }}>
            <p style={{ marginTop: 0 }}>
              Sell {copies} card{copies === 1 ? '' : 's'} for {cardPrice(total)}?
              {lastOnes > 0 && ` ${lastOnes === copies ? (copies === 1 ? "It's your only copy" : 'They are all your only copies') : `${lastOnes} of them ${lastOnes === 1 ? 'is your last copy' : 'are your last copies'}`}, which sell for 75% of their value.`}
            </p>
            <div className="cta-row">
              <button type="button" className="cta" disabled={busy} onClick={sell}>{busy ? 'SELLING...' : 'SELL THEM'}</button>
              <button type="button" className="cta secondary" disabled={busy} onClick={() => setAsking(false)}>KEEP THEM</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

/** Opens packs: each pack's cards start face down, best one last.
 *  index, count: the ones just bought, which are opened before the rest. */
export function PackOpener({ index = null, count = 1, all = 0, onClose }) {
  const { refreshMenuState } = useGame();
  const [result, setResult] = useState(null);
  const [turned, setTurned] = useState(0);
  const [bought, setBought] = useState(index == null ? 0 : count);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [zoom, setZoom] = useState(null);

  const open = async (n) => {
    setBusy(true);
    setError(null);
    try {
      const r = await api.openPacks(n, bought > 0 ? index : null);
      setBought(Math.max(0, bought - n));
      setResult(r);
      setTurned(n > 1 ? 99 : 0);
      refreshMenuState().catch(() => {});
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };
  useEffect(() => { open(all || 1); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const pack = result?.packs?.length === 1 ? result.packs[0] : null;
  const many = useMemo(() => (result && result.packs.length > 1
    ? result.packs.flatMap((p) => p.cards).sort((a, b) => b.value - a.value) : null), [result]);
  const cards = pack?.cards || [];
  const done = many || (pack && turned >= cards.length);
  const left = bought || result?.left || 0;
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
          <div className={`tcard-pack n${cards.length}`}>
            {cards.map((c, i) => {
              const up = i < turned;
              const special = up && i === cards.length - 1 && c.rarity >= 2;
              return (
                <button key={`${c.id}-${i}`} type="button" className={`tcard-flip${up ? '' : ' flipped'}${special || (up && c.finish) ? ` special ${c.kind}` : ''}`}
                  onClick={() => (up ? setZoom(c.id) : setTurned(turned + 1))} aria-label={up ? cardTitle(c) : 'Turn over the next card'}>
                  <span className="tcard-side"><CardFront card={c} /></span>
                  <span className="tcard-side reverse"><CardCover year={c.year} /></span>
                </button>
              );
            })}
          </div>
          {done && (
            <ul className="tcard-pulls">
              {cards.map((c, i) => <li key={i}><strong>{c.name}</strong> {c.finish && <span className="gold">{FINISH_NAMES[c.finish]}{c.serial ? ` ${c.serial}` : ''} </span>}<span className="muted">{cardPrice(c.value)}</span>{c.new && <span className="tag">NEW</span>}</li>)}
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
          {done && left > 0 && <button type="button" className="cta" disabled={busy} onClick={() => open(1)}>OPEN ANOTHER ({left} LEFT)</button>}
          {done && left > 1 && <button type="button" className="cta secondary" disabled={busy} onClick={() => open(left)}>OPEN ALL {left}</button>}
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
