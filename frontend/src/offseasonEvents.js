// Category labels and display order for silly season / offseason events
// (engine.py's record_offseason_event categories). Shared by OffseasonPage
// and history/SeasonRecapLookup so the two views can't drift out of sync.
//
// Verified against every record_offseason_event() call site in engine.py:
// charter, competition, extension, free_agent, manufacturer, move,
// ownership, prospect_retirement, retirement, signing, lower_series_promotion.
//
// "move" (an active driver switching teams) is merged into "Signings",
// per request -- both read as "who's driving what now" to a player.

export const CATEGORY_LABELS = {
  charter: 'Charter Market',
  manufacturer: 'Manufacturer News',
  retirement: 'Retirements',
  prospect_retirement: 'Retirements',
  free_agent: 'Free Agency',
  signing: 'Signings',
  move: 'Signings',
  extension: 'Contract Extensions',
  competition: 'Competition News',
  ownership: 'Ownership Changes',
  lower_series_promotion: 'Development Series Moves',
  other: 'Other News',
};

// Fixed display order, independent of which categories happen to appear
// first in a given season's event list. Anything not listed here (i.e.
// "Competition News", "Ownership Changes", "Other News") is appended after,
// in the order it's first encountered, so unusual events still show up
// without needing this list updated for every category that might exist.
export const CATEGORY_ORDER = [
  'Charter Market',
  'Manufacturer News',
  'Retirements',
  'Free Agency',
  'Signings',
  'Development Series Moves',
  'Contract Extensions',
];

export function groupOffseasonEvents(events) {
  const groups = {};
  for (const event of events || []) {
    const label = CATEGORY_LABELS[event.category] || 'Other News';
    if (!groups[label]) groups[label] = [];
    groups[label].push(event.text);
  }

  const ordered = {};
  for (const label of CATEGORY_ORDER) {
    if (groups[label]) {
      ordered[label] = groups[label];
      delete groups[label];
    }
  }
  // Anything left over (categories not in CATEGORY_ORDER) goes after, in
  // whatever order Object.keys gives us -- still grouped and labeled
  // correctly, just not part of the fixed-order set.
  for (const label of Object.keys(groups)) {
    ordered[label] = groups[label];
  }

  return ordered;
}
