import { seriesName } from '../api/useApiData';
import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';

/**
 * Hall of Fame voting modal. Only renders its contents once explicitly
 * opened (via the `open` prop) -- unlike the old behavior, this never
 * pops up unprompted. Used from both the home screen's "Vote for Hall of
 * Fame" button and the Hall of Fame history screen.
 */
// "63 Cup wins · 2 titles". A driver voted in for another series says which:
// his titles are listed there, not in Cup.
function bioLine(bio) {
  if (bio.crew_chief) return `Crew chief · ${bio.wins} Cup wins${bio.titles > 0 ? ` · ${bio.titles} Cup title${bio.titles === 1 ? '' : 's'}` : ''}`;
  const titled = (bio.accomplishments || []).filter((a) => /Series Champion$/.test(a));
  const other = bio.titles > 0 && !titled.some((a) => a.includes(seriesName('cup'))) && titled.length
    ? titled[0].replace(/^[\d,\s]*(NASCAR )?/, '').replace(/ Series Champion$/, '') : null;
  const series = other || 'Cup';
  return [bio.wins > 0 && `${bio.wins} ${series} win${bio.wins === 1 ? '' : 's'}`,
    bio.titles > 0 && `${bio.titles} ${series} title${bio.titles === 1 ? '' : 's'}`, bio.chief_wins > 0 && `${bio.chief_wins} as a crew chief`].filter(Boolean).join(' · ');
}

export default function HofVoteModal({ open, onClose, onVoted }) {
  const { data, loading, refetch } = useApiData(() => (open ? api.hofPendingVote() : Promise.resolve(null)), [open]);
  const [votes, setVotes] = useState([]);
  const [submitted, setSubmitted] = useState(false);
  const [result, setResult] = useState(null);

  if (!open) return null;

  const toggleVote = (driver) => {
    setVotes(prev =>
      prev.includes(driver)
        ? prev.filter(d => d !== driver)
        : prev.length < 2 ? [...prev, driver] : prev
    );
  };

  const handleVote = async () => {
    const res = await api.hofVote(votes.length > 0 ? votes : []);
    setResult(res);
    setSubmitted(true);
    if (onVoted) onVoted(res);
  };

  const handleClose = () => {
    setVotes([]);
    setSubmitted(false);
    setResult(null);
    onClose();
  };

  const candidates = (data && data.candidates) || [];

  return (
    <div style={{
      position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)',
      zIndex: 1000, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '1.25rem',
    }} onClick={(e) => { if (e.target === e.currentTarget) handleClose(); }}>
      <div style={{
        background: 'var(--panel)', border: '1px solid var(--panel-light)',
        borderRadius: '0.6rem', padding: '1.75rem', maxWidth: '32.5rem', width: '100%',
        boxShadow: '0 1.5rem 3rem rgba(0,0,0,0.45)',
      }}>
        {loading ? (
          <p className="muted">Loading ballot...</p>
        ) : submitted && result ? (
          <div style={{ textAlign: 'center' }}>
            <div style={{ fontFamily: 'var(--font-pixel)', color: 'var(--gold)', fontSize: '1.4rem', marginBottom: '0.75rem' }}>
              CLASS OF {result.class_year}
            </div>
            <p style={{ marginBottom: '1rem' }}>
              {result.inducted.length > 0
                ? `${result.inducted.join(' and ')} ${result.inducted.length === 1 ? 'has been' : 'have been'} inducted into the Hall of Fame.`
                : 'No drivers were inducted this year.'}
            </p>
            <button className="cta" onClick={handleClose}>CLOSE</button>
          </div>
        ) : !data ? (
          <div style={{ textAlign: 'center' }}>
            <p className="muted">No Hall of Fame vote is available right now.</p>
            <button className="cta secondary" onClick={handleClose}>CLOSE</button>
          </div>
        ) : (
          <>
            <div style={{ fontFamily: 'var(--font-pixel)', color: 'var(--gold)', fontSize: '1.3rem', marginBottom: '0.25rem', letterSpacing: 1 }}>
              ★ HALL OF FAME ★
            </div>
            <p className="muted" style={{ marginBottom: '1rem' }}>
              Vote for up to 2 inductees for the Class of {data.class_year}.
              {votes.length > 0 ? ` ${votes.length}/2 selected.` : ''}
            </p>
            <div style={{ maxHeight: '20rem', overflowY: 'auto', marginBottom: '1rem' }}>
              {candidates.map(c => {
                const selected = votes.includes(c.driver);
                const bio = c.biography || {};
                return (
                  <div
                    key={c.driver}
                    onClick={() => toggleVote(c.driver)}
                    style={{
                      padding: '10px 14px', marginBottom: '0.5rem', borderRadius: '0.35em', cursor: 'pointer',
                      border: `1px solid ${selected ? 'var(--gold)' : 'var(--panel-light)'}`,
                      background: selected ? 'rgba(201,160,78,0.12)' : 'transparent',
                      display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                    }}
                  >
                    <div>
                      <strong>{c.driver}</strong>
                      <span className="muted" style={{ marginLeft: '0.625rem', fontSize: '0.85rem' }}>
                        {bioLine(bio)}
                      </span>
                    </div>
                    {selected && <span style={{ color: 'var(--gold)' }}>✓</span>}
                  </div>
                );
              })}
            </div>
            <div className="cta-row">
              <button className="cta" onClick={handleVote} disabled={votes.length === 0}>
                {votes.length > 0 ? `VOTE (${votes.length})` : 'SELECT A DRIVER'}
              </button>
              <button className="cta secondary" onClick={handleClose}>CANCEL</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
