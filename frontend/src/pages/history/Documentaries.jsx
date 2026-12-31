import React, { useState } from 'react';
import { api } from '../../api/client';
import { useApiData } from '../../api/useApiData';
import { Loading, ErrorBox, EmptyState } from '../../components/Common';
import NumberBadge from '../../components/NumberBadge';
import HighlightedText from '../../components/HighlightedText';
import { DriverNameLink } from '../../components/DriverCardModal';
import { useNameCardModals } from '../../components/useNameCardModals';
import { ordinal } from '../../format';

const Car = ({ car, size = 'md' }) => <NumberBadge number={car.number} colors={car.number_colors} driverName={car.driver} size={size} />;

/** The points lead over the last races, above and below even. */
function GapChart({ cars, points }) {
  const W = 480, H = 170, L = 14, R = 14, T = 26, B = 30;
  const values = points.map((p) => p.gap);
  const high = Math.max(5, ...values), low = Math.min(0, ...values), span = high - low || 1;
  const x = (i) => L + (i * (W - L - R)) / Math.max(1, points.length - 1);
  const y = (v) => T + ((high - v) * (H - T - B)) / span;
  const last = (n) => n.split(' ').filter((p) => !/^(Jr\.?|Sr\.?|II|III|IV)$/.test(p)).slice(1).join(' ') || n;
  const first = points[0], end = points[points.length - 1];
  const says = (g) => (g === 0 ? 'TIED' : `${last(cars[g > 0 ? 0 : 1].driver).toUpperCase()} BY ${Math.abs(g)}`);
  return (
    <div className="doc-gap">
      <div className="doc-label">{last(cars[0].driver).toUpperCase()}&apos;S LEAD OVER {last(cars[1].driver).toUpperCase()}</div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`From ${says(first.gap)} after race ${first.race} to ${says(end.gap)} after race ${end.race}`}>
        <line x1={L} x2={W - R} y1={y(0)} y2={y(0)} className="doc-even" />
        <polyline points={points.map((p, i) => `${x(i)},${y(p.gap)}`).join(' ')} className="doc-line" />
        {points.map((p, i) => <circle key={p.race} cx={x(i)} cy={y(p.gap)} r={i === points.length - 1 ? 6 : 4} className="doc-dot"><title>{`Race ${p.race}: ${says(p.gap)}`}</title></circle>)}
        <text x={L} y={points.length > 1 && points[1].gap > first.gap ? Math.min(H - 22, y(first.gap) + 20) : Math.max(14, y(first.gap) - 11)}>{says(first.gap)}</text>
        <text x={W - R} y={Math.max(14, y(end.gap) - 13)} textAnchor="end" className="gold">{says(end.gap)}</text>
        <text x={L} y={H - 6}>RACE {first.race}</text>
        <text x={W - R} y={H - 6} textAnchor="end">RACE {end.race}</text>
      </svg>
    </div>
  );
}

function Art({ art }) {
  switch (art.kind) {
    case 'wins':
      return <div className="doc-art doc-wins">{art.rows.map((r, i) => <div key={i}><Car car={r} /><span>{r.track}</span></div>)}</div>;
    case 'climb':
      return (
        <div className="doc-art">
          <div className="doc-climb"><b>{art.from}</b><i className={art.down ? 'down' : ''} /><b className={art.down ? '' : 'gold'}>{art.to}</b><Car car={art.car} size="lg" /></div>
          {art.note && <div className="doc-label">{art.note.toUpperCase()}</div>}
        </div>
      );
    case 'big':
      return <div className="doc-art doc-big"><Car car={art.car} size="lg" /><b className="gold">{art.number}</b><span className="doc-label">{art.label.toUpperCase()}</span></div>;
    case 'car':
      return <div className="doc-art doc-big"><Car car={art.car} size="xl" /></div>;
    case 'feud':
      return (
        <div className="doc-art">
          <div className="doc-feud"><Car car={art.cars[0]} size="lg" /><span>VS</span><Car car={art.cars[1]} size="lg" /></div>
          {art.note
            ? <div className="doc-label">{art.note.toUpperCase()}</div>
            : <><div className="heat-bar"><i style={{ width: `${art.to}%` }} /></div><div className="doc-label">HEAT WENT FROM {art.from} TO {art.to}</div></>}
        </div>
      );
    case 'table':
      return (
        <div className="doc-art doc-table">
          {art.rows.map((r, i) => (
            <React.Fragment key={r.driver}>
              {i > 0 && art.rows[i - 1].in === true && r.in === false && <div className="doc-cut">CUTOFF</div>}
              <div><b className="gold">{ordinal(r.place)}</b><Car car={r} size="sm" /><span>{r.driver}</span><b>{r.points?.toLocaleString()}</b></div>
            </React.Fragment>
          ))}
        </div>
      );
    case 'gap':
      return <div className="doc-art"><GapChart cars={art.cars} points={art.points} /></div>;
    case 'years':
      return <div className="doc-art"><YearBars art={art} /></div>;
    case 'two':
      return (
        <div className="doc-art doc-two">
          {art.sides.map((s) => (
            <div key={s.label}><Car car={s.car} size="lg" /><div className="doc-label">{s.label.toUpperCase()}</div>{s.rows.map((r) => <div key={r.text}><b className="gold">{r.n}</b> {r.text}</div>)}</div>
          ))}
        </div>
      );
    default:
      return null;
  }
}

/** Where he finished (or how much he won) each season. */
function YearBars({ art }) {
  const W = 480, H = 170, T = 24, B = 24, n = art.values.length, step = (W - 20) / n;
  const known = art.values.filter((v) => v != null), top = Math.max(1, ...known);
  return (
    <div className="doc-gap">
      <div className="doc-label">{art.label.toUpperCase()}</div>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={art.label}>
        {art.values.map((v, i) => {
          if (v == null) return null;
          const h = Math.max(v || !art.wins ? 6 : 2, ((art.wins ? v / top : (top + 1 - v) / top)) * (H - T - B));
          const x = 10 + i * step, y = H - B - h, gold = art.gold.includes(v);
          return (
            <g key={i}>
              <rect x={x + 1.5} y={y} width={Math.min(step - 3, 60)} height={h} rx="2" className={gold ? 'doc-bar gold' : 'doc-bar'}><title>{`${art.first + i}: ${art.wins ? v : ordinal(v)}`}</title></rect>
              <text x={x + 1.5 + Math.min(step - 3, 60) / 2} y={y - 5} textAnchor="middle" className={gold ? 'gold' : ''}>{v}</text>
            </g>
          );
        })}
        <text x="10" y={H - 6}>{art.first}</text>
        {n > 1 && <text x={W - 10} y={H - 6} textAnchor="end">{art.first + n - 1}</text>}
      </svg>
    </div>
  );
}

/** One documentary: a season's, or a driver's. */
export function Film({ data, header, openDriver, openTeam }) {
  const text = (t) => <HighlightedText text={t} knownNames={data.names} knownTeamNames={data.teams} onOpenDriver={openDriver} onOpenTeam={openTeam} />;
  return (
    <article className="documentary">
      <header className="doc-head">
        <div className="doc-label">{header}</div>
        <h1>{data.title}</h1>
        <div className="muted">{data.subtitle}</div>
        <div className="doc-faces">{data.faces.map((f, i) => <Car key={i} car={f} size="lg" />)}</div>
      </header>
      {data.chapters.map((c, i) => (
        <section key={i} className="doc-chapter">
          <div className="doc-label">CHAPTER {i + 1}</div>
          <h2>{c.title}</h2>
          <Art art={c.art} />
          {c.paragraphs.map((p, k) => <p key={k}>{text(p)}</p>)}
          {c.quote && (
            <blockquote className="story-quote">
              {c.quote.then
                ? <>&ldquo;{c.quote.first},&rdquo; {c.quote.by} told NASCAR News, &ldquo;{c.quote.then}{/[.!?]$/.test(c.quote.then) ? '' : '.'}&rdquo;</>
                : <>&ldquo;{c.quote.first}{/[.!?]$/.test(c.quote.first) ? '' : ','}&rdquo; {c.quote.by} told NASCAR News.</>}
            </blockquote>
          )}
        </section>
      ))}
      <footer className="doc-credits">
        <div className="doc-label">{data.films ? 'THE NUMBERS' : 'CREDITS'}</div>
        {data.credits.map((c) => <div key={c.label}><span className="muted">{c.label}</span><span>{c.driver ? <><DriverNameLink name={c.driver} onOpen={openDriver} />{c.note && ` (${c.note})`}</> : c.note}</span></div>)}
      </footer>
    </article>
  );
}

/** Every finished season's story, in chapters. */
export default function Documentaries({ start = null }) {
  const [year, setYear] = useState(start);
  const { data, error, loading, refetch } = useApiData(() => api.documentary(year), [year]);
  const { openDriver, openTeam, Modals } = useNameCardModals();
  if (loading && !data) return <Loading />;
  if (error) return <ErrorBox error={error} onRetry={refetch} />;
  if (!data) return null;
  if (!data.years.length) return <div className="box"><div className="box-title">SEASON DOCUMENTARIES</div><EmptyState>Finish a season and its documentary will be here.</EmptyState></div>;
  return (
    <div className="box">
      <div className="box-title-row">
        <div className="box-title">SEASON DOCUMENTARIES</div>
        <select value={data.year} onChange={(e) => setYear(Number(e.target.value))} aria-label="Season">{data.years.map((y) => <option key={y} value={y}>{y}</option>)}</select>
      </div>
      <Film data={data} header={`THE ${data.year} SEASON`} openDriver={openDriver} openTeam={openTeam} />
      <Modals />
    </div>
  );
}
