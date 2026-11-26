import React from 'react';
import { DriverNameLink } from './DriverCardModal';
import { TeamNameLink } from './TeamCardModal';
import { ManufacturerNameLink } from './ManufacturerCardModal';

/**
 * Renders `text` with any substring matching a name in `knownNames`
 * (drivers), `knownTeamNames` (teams), or `knownManufacturerNames`
 * (manufacturers) wrapped in the matching clickable link. Plain text
 * otherwise. Used for offseason move descriptions ("Kyle Larson re-signs
 * with Hendrick Motorsports...", "X and Y merge to form Z...", "Hyundai
 * joins NASCAR with...") where driver, team, AND manufacturer names
 * appear inside free-form sentences rather than as separate structured
 * fields.
 *
 * Matching is longest-name-first (across all three lists combined) so a
 * short name that happens to be a substring of a longer one (rare, but
 * e.g. distinguishing two drivers who share a last name, or a team name
 * that's a prefix of another) doesn't steal the match -- and matches only
 * when the name isn't inside a longer word, so e.g. "Ty" doesn't match
 * inside "Tyler". (Not \b: a name ending in a period, like "Dale
 * Earnhardt Jr." or "Kevin Harvick Inc.", has no word boundary after the
 * period, so \b never matched it.)
 */
export default function HighlightedText({ text, knownNames, knownTeamNames, knownManufacturerNames, onOpenDriver, onOpenTeam, onOpenManufacturer }) {
  const driverNames = knownNames || [];
  const teamNames = knownTeamNames || [];
  const manufacturerNames = knownManufacturerNames || [];
  if (!text || (driverNames.length === 0 && teamNames.length === 0 && manufacturerNames.length === 0)) {
    return <>{text}</>;
  }

  const entries = [
    ...driverNames.map((name) => ({ name, type: 'driver' })),
    ...teamNames.map((name) => ({ name, type: 'team' })),
    ...manufacturerNames.map((name) => ({ name, type: 'manufacturer' })),
  ].sort((a, b) => b.name.length - a.name.length);

  const pattern = entries
    .map((e) => e.name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
    .join('|');
  // (^|non-letter/digit) before, no letter/digit right after. A capture
  // group rather than a lookbehind, which older Safari can't parse.
  const regex = new RegExp(`(^|[^A-Za-z0-9])(${pattern})(?![A-Za-z0-9])`, 'g');
  const entryByName = new Map(entries.map((e) => [e.name, e.type]));

  const parts = [];
  let lastIndex = 0;
  let match;
  let key = 0;

  while ((match = regex.exec(text)) !== null) {
    const name = match[2];
    const start = match.index + match[1].length;
    if (start > lastIndex) {
      parts.push(<React.Fragment key={key++}>{text.slice(lastIndex, start)}</React.Fragment>);
    }
    const matchType = entryByName.get(name);
    if (matchType === 'team') {
      parts.push(<TeamNameLink key={key++} name={name} onOpen={onOpenTeam} />);
    } else if (matchType === 'manufacturer') {
      parts.push(<ManufacturerNameLink key={key++} name={name} onOpen={onOpenManufacturer} />);
    } else {
      parts.push(<DriverNameLink key={key++} name={name} onOpen={onOpenDriver} />);
    }
    lastIndex = start + name.length;
    // The character before the next name may be the one right after this
    // one -- don't let the consumed prefix swallow it.
    regex.lastIndex = lastIndex;
  }
  if (lastIndex < text.length) {
    parts.push(<React.Fragment key={key++}>{text.slice(lastIndex)}</React.Fragment>);
  }

  return <>{parts}</>;
}
