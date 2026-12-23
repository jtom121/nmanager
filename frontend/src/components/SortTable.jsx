import React, { Children, Fragment, cloneElement, isValidElement, useLayoutEffect, useRef, useState } from 'react';

/**
 * A <table> whose column headers sort it: click once to sort (most first for
 * stats, best first for positions, A-Z for names), again to reverse, a third
 * time for the usual order. Used in place of <table> everywhere.
 *
 * It sorts by what each cell shows, so any table works without describing its
 * columns. Left alone: tables with fields to fill in, a blank header, and rows
 * that share a cell (rowSpan).
 */

// Headers where the smallest number is the best or the natural start.
const LOW_FIRST = /^(.* #|pos|position|#|no\.?|number|rank|seed|lap|race|week|wk|start|started|finish|r\d+|((chase|best|avg\.?|average|qual\.?) ?)+(avg\.?|fin\.?|finish|start|pos\.?|position)?)$/i;
const UNITS = { K: 1e3, M: 1e6, B: 1e9 };
const BLANK = /^[-–—\s]*$/;

function cellText(cell) {
  if (!cell) return '';
  // Beside a name, the number badge, tags and flag aren't what's sorted.
  const copy = cell.cloneNode(true);
  copy.querySelectorAll('[data-number-badge], .tag, .driver-flag').forEach((el) => el.remove());
  const text = copy.textContent.trim();
  return BLANK.test(text) ? cell.textContent.trim() : text;
}

/** A cell as a number, or null: "$1.5M", "+3", "12th", "45.2%", "1:02.5". */
function toNumber(text) {
  const t = text.replace(/\u2212/g, '-').replace(/,/g, '');
  const time = t.match(/^(\d+):(\d\d(?:\.\d+)?)\b/);
  if (time) return Number(time[1]) * 60 + Number(time[2]);
  const m = t.match(/^([-+]?)\s*[$#]?\s*([-+]?\d+(?:\.\d+)?|\.\d+)([KMB]\b)?/);
  return m ? (m[1] === '-' ? -1 : 1) * Number(m[2]) * (UNITS[m[3]] || 1) : null;
}

function toDate(text) {
  return /\d{4}/.test(text) && (/[a-z]{3}/i.test(text) || /\d\/\d/.test(text)) ? Date.parse(text) : NaN;
}

function cellAt(row, col) {
  let at = 0;
  for (const cell of row.cells) {
    if (at === col) return cell;
    at += cell.colSpan;
    if (at > col) return null;
  }
  return null;
}

const headerLabel = (th) => th.textContent.trim();

/** The headers of a table that can be sorted by: [{th, col}]. */
function sortableHeaders(table) {
  const head = table.tHead;
  const body = table.tBodies[0];
  if (!head || !head.rows.length || !body || body.rows.length < 2) return [];
  if (body.querySelector('input, select, textarea, td[rowspan]:not([rowspan="1"])')) return [];
  let col = 0;
  const out = [];
  for (const th of head.rows[head.rows.length - 1].cells) {
    if (headerLabel(th) && th.colSpan === 1) out.push({ th, col });
    col += th.colSpan;
  }
  return out;
}

/** The rows' order for one column, as original indexes; blanks always last. */
function sortedOrder(rows, col, dir) {
  const cells = rows.map(({ tr, index, divider }) => {
    const cell = divider || !tr ? null : cellAt(tr, col);
    const stars = cell && cell.querySelector('.star-rating[title]');
    return { index, divider, text: stars ? stars.getAttribute('title') : cellText(cell) };
  });
  const filled = cells.filter((c) => !BLANK.test(c.text));
  const parse = (fn) => cells.forEach((c) => { c.value = BLANK.test(c.text) ? null : fn(c.text); if (Number.isNaN(c.value)) c.value = null; });
  parse(toDate);
  let ranked = filled.filter((c) => c.value !== null).length > filled.length * 0.6;
  if (!ranked) {
    parse(toNumber);
    ranked = filled.filter((c) => c.value !== null).length > filled.length * 0.6;
  }
  const sign = dir === 'asc' ? 1 : -1;
  // Groups: real values, words in a number column (DNF), blanks, divider lines.
  const group = (c) => (c.divider ? 3 : BLANK.test(c.text) ? 2 : ranked && c.value === null ? 1 : 0);
  return cells.sort((a, b) => {
    const g = group(a) - group(b);
    if (g || group(a) > 1) return g || a.index - b.index;
    const d = ranked && a.value !== null ? a.value - b.value : a.text.localeCompare(b.text, undefined, { numeric: true, sensitivity: 'base' });
    return d * sign || a.index - b.index;
  }).map((c) => c.index);
}

const isDivider = (row) => {
  const cells = Children.toArray(row.props.children).filter(isValidElement);
  return cells.length === 1 && Number(cells[0].props.colSpan) > 1;
};

/** <tbody>'s rows as units that move together (a fragment's rows stay put). */
function bodyUnits(body) {
  return Children.toArray(body.props.children).filter(isValidElement).map((el) => {
    const rows = el.type === Fragment ? Children.toArray(el.props.children).filter(isValidElement) : [el];
    return { el, key: el.key, rows };
  });
}

// Divider lines mean nothing once the rows around them move.
function drawUnit(unit, sorted) {
  const rows = unit.rows.map((r) => (sorted && r.type === 'tr' && isDivider(r) ? cloneElement(r, { hidden: true }) : r));
  return unit.el.type === Fragment ? <Fragment key={unit.key}>{rows}</Fragment> : rows[0];
}

export default function SortTable({ children, ...props }) {
  const ref = useRef(null);
  const [sort, setSort] = useState(null);   // { col, dir, label }
  const [order, setOrder] = useState(null); // unit keys, sorted
  const lastKeys = useRef([]);

  const parts = Children.toArray(children);
  const body = parts.find((c) => isValidElement(c) && c.type === 'tbody');
  const units = body ? bodyUnits(body) : [];
  let shown = units;
  if (sort && order) {
    const rank = new Map(order.map((k, i) => [k, i]));
    shown = [...units].sort((a, b) => (rank.get(a.key) ?? 1e9) - (rank.get(b.key) ?? 1e9));
  }

  // The rows' real values are only known once drawn: put them in order (and
  // keep them there as the numbers change) before the browser paints.
  useLayoutEffect(() => {
    const table = ref.current;
    if (!table) return;
    const heads = sortableHeaders(table);
    const active = sort && heads.find((h) => h.col === sort.col && h.th.textContent.trim() === sort.label);
    if (table.tHead) table.tHead.querySelectorAll('th[data-sortable]').forEach((th) => {
      if (!heads.some((h) => h.th === th)) { ['data-sortable', 'data-sort', 'aria-sort', 'tabindex'].forEach((a) => th.removeAttribute(a)); }
    });
    heads.forEach(({ th }) => {
      const on = active && active.th === th;
      th.setAttribute('data-sortable', '');
      th.setAttribute('tabindex', '0');
      if (on) { th.setAttribute('data-sort', sort.dir); th.setAttribute('aria-sort', sort.dir === 'asc' ? 'ascending' : 'descending'); }
      else { th.removeAttribute('data-sort'); th.removeAttribute('aria-sort'); }
    });
    if (!sort) return;
    const keys = units.map((u) => u.key);
    const before = lastKeys.current;
    lastKeys.current = keys;
    // The columns changed (another list), or the list was turned around
    // (Newest first / Oldest first): back to the table's own order.
    const flipped = keys.length > 1 && keys.length === before.length && keys.every((k, i) => k === before[before.length - 1 - i]);
    if (!active || flipped) { setSort(null); setOrder(null); return; }
    const trs = [...table.tBodies[0].rows];
    if (trs.length !== shown.reduce((n, u) => n + u.rows.length, 0)) { setSort(null); setOrder(null); return; }
    const place = new Map(units.map((u, i) => [u.key, i]));
    let at = 0;
    const rows = shown.map((u) => {
      const main = u.rows.findIndex((r) => r.type !== 'tr' || !isDivider(r));
      const row = { index: place.get(u.key), divider: main < 0, tr: main < 0 ? null : trs[at + main] };
      at += u.rows.length;
      return row;
    }).sort((a, b) => a.index - b.index);
    const next = sortedOrder(rows, sort.col, sort.dir).map((i) => keys[i]);
    if (!order || next.length !== order.length || next.some((k, i) => k !== order[i])) setOrder(next);
  });

  const onHeader = (e) => {
    if (e.type === 'keydown' && e.key !== 'Enter' && e.key !== ' ') return;
    const th = e.target.closest('th');
    if (!th || !ref.current || th.closest('table') !== ref.current || !th.hasAttribute('data-sortable')) return;
    if (e.target.closest('button, a, input, select')) return;
    if (e.type === 'keydown') e.preventDefault();
    const { col } = sortableHeaders(ref.current).find((h) => h.th === th) || {};
    if (col === undefined) return;
    const label = headerLabel(th);
    if (!sort || sort.col !== col) {
      const texts = [...ref.current.tBodies[0].rows].map((r) => cellAt(r, col)).filter(Boolean);
      const filled = texts.map((c) => (c.querySelector('.star-rating[title]') ? '1' : cellText(c))).filter((t) => !BLANK.test(t));
      const numeric = filled.filter((t) => toNumber(t) !== null || !Number.isNaN(toDate(t))).length > filled.length * 0.6;
      lastKeys.current = [];
      setOrder(null);
      setSort({ col, label, dir: !numeric || LOW_FIRST.test(label) ? 'asc' : 'desc', first: true });
    } else if (sort.first) {
      setSort({ ...sort, dir: sort.dir === 'asc' ? 'desc' : 'asc', first: false });
    } else {
      setSort(null);
      setOrder(null);
    }
  };

  return (
    <table {...props} ref={ref} onClick={onHeader} onKeyDown={onHeader}>
      {parts.map((p) => (p === body ? cloneElement(body, {}, shown.map((u) => drawUnit(u, !!sort))) : p))}
    </table>
  );
}
