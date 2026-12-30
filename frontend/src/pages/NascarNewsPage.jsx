import React, { useState } from 'react';
import { api } from '../api/client';
import { useApiData } from '../api/useApiData';
import { Loading, ErrorBox } from '../components/Common';
import { RumorTracker } from '../components/SillySeasonBits';
import PaintSchemes from '../components/PaintSchemes';
import Rivalries from '../components/Rivalries';
import SortTable from '../components/SortTable';

// Newer stories carry their category from the game itself; this keyword
// guess is only a fallback for older archived weeks that predate that.
function inferCategory(text) {
  const t = text.toLowerCase();
  const has = (...words) => words.some((w) => new RegExp(`\\b${w}`).test(t));
  if (has('suspend', 'penalt', 'disqualif', 'official')) return 'OFFICIATING';
  if (has('retire', 'final season')) return 'CAREER';
  if (has('contract', 'free agent', 'silly season', 'signs ', 'signing')) return 'SILLY SEASON';
  if (has('sponsor', 'brands?\\b', 'merchandise', 'charter')) return 'BUSINESS';
  if (has('injur', 'recover', 'sidelined')) return 'INJURY';
  if (has('prospect', 'rookie')) return 'PROSPECTS';
  if (has('championship', 'title', 'chase', 'playoff')) return 'CHAMPIONSHIP';
  if (has('points\\b', 'standings')) return 'STANDINGS';
  if (has('manufacturer', 'chevy', 'chevrolet', 'ford\\b', 'toyota', 'dodge')) return 'MANUFACTURERS';
  if (has('crew chief', 'pit crew', 'setup', 'strategy', 'tires?\\b')) return 'TECH & STRATEGY';
  if (has('wins?\\b', 'won\\b', 'streak', 'victory')) return 'RACE RESULTS';
  return 'GARAGE REPORT';
}

function storyCategory(story) {
  return story.category || inferCategory(story.headline ?? String(story));
}

const BYLINES = [
  'By Staff Reporter', 'By NASCAR Wire Service', 'By Our Garage Correspondent',
  'By Pit Road Desk', 'By Special Correspondent', 'By Cup Series Staff',
];

function getByline(text) {
  let hash = 0;
  for (let i = 0; i < text.length; i++) hash = (hash * 31 + text.charCodeAt(i)) | 0;
  return BYLINES[Math.abs(hash) % BYLINES.length];
}

// Article bodies are plain text with paragraphs separated by a blank line
// (matches the "\n\n".join(...) shape the backend builds them with).
function getParagraphs(article) {
  if (!article) return [];
  return article.split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean);
}

// A short lede preview for the newspaper grid: the article's first prose
// paragraph (stat blocks and lists -- like a race report's -- are skipped),
// trimmed to a clean word boundary. Returns { text, cut } so a trimmed
// preview can trail into "..." and a complete one doesn't.
function getPreview(article, maxLen = 220) {
  const paragraphs = getParagraphs(article).filter((p) => !p.includes('\n'));
  if (!paragraphs.length) return { text: '', cut: false };
  const first = paragraphs[0];
  if (first.length <= maxLen) return { text: first, cut: false };
  const cut = first.slice(0, maxLen);
  const lastSpace = cut.lastIndexOf(' ');
  return { text: (lastSpace > 0 ? cut.slice(0, lastSpace) : cut).trim(), cut: true };
}

function Article({ story, isLead, onReadMore }) {
  const text = story.headline ?? story;
  const article = story.article ?? null;
  const preview = article ? getPreview(article) : { text: '', cut: false };
  const isRaceReport = !!article && !preview.text;
  const category = storyCategory(story);
  const byline = getByline(text);

  return (
    <article className={`np-article${isLead ? ' np-article--lead' : ''}`}>
      <div className="np-category">{category}</div>
      <h2 className="np-headline">{text}</h2>
      <div className="np-byline">{byline}</div>
      <div className="np-rule" />
      {article && (
        <p className="np-body">
          {preview.text}
          {preview.cut ? '\u2026 ' : (preview.text ? ' ' : '')}
          <button className="np-readmore" onClick={() => onReadMore(story)}>
            {isRaceReport ? '[Read the Race Report]' : '[Read More]'}
          </button>
        </p>
      )}
    </article>
  );
}

function ReadMoreModal({ story, onClose }) {
  const paragraphs = getParagraphs(story.article);
  const category = storyCategory(story);
  const byline = getByline(story.headline);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: '40rem' }}>
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <div className="np-category">{category}</div>
        <h2 className="np-headline" style={{ fontSize: '1.8rem' }}>{story.headline}</h2>
        <div className="np-byline">{byline}</div>
        <div className="np-rule" />
        {paragraphs.map((p, i) => (
          <p key={i} className="np-body" style={{ whiteSpace: 'pre-wrap', marginTop: i === 0 ? 0 : 10 }}>{p}</p>
        ))}
      </div>
    </div>
  );
}

function SeasonPreviewInline() {
  const { data, loading, error } = useApiData(() => api.seasonPreview(), []);
  if (loading || error || !data) return null;
  return (
    <div className="box" style={{ marginTop: '0.75rem', textAlign: 'left' }}>
      <div className="box-title">{data.year} SEASON PREVIEW</div>
      <p style={{ color: 'var(--gold)', marginTop: 0 }}>
        Predicted Champion: <strong>{data.predicted_champion}</strong>
      </p>
      {data.notes.map((note, i) => (
        <p key={i} className="muted" style={{ marginTop: '0.375rem' }}>{note}</p>
      ))}
    </div>
  );
}

function SeasonPreviewModal({ onClose }) {
  const { data, error, loading } = useApiData(() => api.seasonPreview(), []);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-card" onClick={e => e.stopPropagation()} style={{ maxWidth: '37.5rem' }}>
        <button className="modal-close" onClick={onClose} aria-label="Close">X</button>
        <div className="box-title">
          {data ? `${data.year} SEASON PREVIEW` : 'SEASON PREVIEW'}
        </div>
        {loading && <Loading />}
        {error && <ErrorBox error={error} />}
        {data && (
          <div>
            <p style={{ color: 'var(--gold)', marginTop: 0 }}>
              Predicted Champion: <strong>{data.predicted_champion}</strong>
            </p>
            {data.notes.map((note, i) => (
              <p key={i} className="muted" style={{ marginTop: '0.5rem' }}>{note}</p>
            ))}
            <div className="section-heading" style={{ marginTop: '1rem' }}>PREDICTED CHASE FIELD</div>
            <div className="table-scroll">
              <SortTable>
                <thead>
                  <tr><th>#</th><th>Driver</th><th>Team</th></tr>
                </thead>
                <tbody>
                  {data.predicted_chase.map((row) => (
                    <tr key={row.position}>
                      <td className="pos-num">{row.position}</td>
                      <td>{row.driver}</td>
                      <td>{row.team}</td>
                    </tr>
                  ))}
                </tbody>
              </SortTable>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// NASCAR News: the weekly newspaper, and the Rumor Tracker tab.
export default function NascarNewsPage() {
  const [tab, setTab] = useState('news');
  return (
    <div>
      <div className="nav-row">
        <button type="button" className={`nav-btn${tab === 'news' ? ' active' : ''}`} onClick={() => setTab('news')}>News</button>
        <button type="button" className={`nav-btn${tab === 'rumors' ? ' active' : ''}`} onClick={() => setTab('rumors')}>Rumor Tracker</button>
        <button type="button" className={`nav-btn${tab === 'rivalries' ? ' active' : ''}`} onClick={() => setTab('rivalries')}>Rivalries</button>
        <button type="button" className={`nav-btn${tab === 'schemes' ? ' active' : ''}`} onClick={() => setTab('schemes')}>Paint Schemes</button>
      </div>
      {tab === 'news' ? <NewsPaper /> : tab === 'rumors' ? <RumorTracker /> : tab === 'rivalries' ? <Rivalries /> : <PaintSchemes />}
    </div>
  );
}

function NewsPaper() {
  const [selectedWeekKey, setSelectedWeekKey] = useState('');
  const { data: liveData, error: liveError, loading: liveLoading } = useApiData(() => api.nascarNewsFull(), []);
  const { data: historyData } = useApiData(() => api.nascarNewsHistory(), []);
  const {
    data: archivedData, error: archivedError, loading: archivedLoading,
  } = useApiData(
    () => (selectedWeekKey ? api.nascarNewsHistoryEntry(selectedWeekKey) : Promise.resolve(null)),
    [selectedWeekKey]
  );
  const [showPreview, setShowPreview] = useState(false);
  const [readMoreStory, setReadMoreStory] = useState(null);

  const viewingPastWeek = !!selectedWeekKey;
  const data = viewingPastWeek ? archivedData : liveData;
  const loading = viewingPastWeek ? archivedLoading : liveLoading;
  const error = viewingPastWeek ? archivedError : liveError;

  if (loading) return <Loading />;
  if (error) return <ErrorBox error={error} />;
  if (!data) return null;

  const { heading, stories, has_season_preview, show_preview_in_news } = data;
  const [dateline, ...subheadParts] = heading.split(': ');
  const subhead = subheadParts.join(': ');
  const weeks = historyData?.weeks || [];

  const [lead, ...rest] = stories;
  const pairs = [];
  for (let i = 0; i < rest.length; i += 2) {
    pairs.push(rest.slice(i, i + 2));
  }

  return (
    <div>
      {showPreview && <SeasonPreviewModal onClose={() => setShowPreview(false)} />}
      {readMoreStory && <ReadMoreModal story={readMoreStory} onClose={() => setReadMoreStory(null)} />}

      <div className="newspaper">
        <header className="np-masthead">
          <div className="np-edition">{dateline}</div>
          <div className="np-masthead-title">THIS WEEK IN NASCAR</div>
          <div className="np-subhead">{subhead || 'CUP SERIES EDITION'}</div>

          {weeks.length > 0 && (
            <div style={{ marginTop: '0.75rem', display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <label htmlFor="np-week-select" className="muted" style={{ fontSize: '1.0rem' }}>VIEW A PAST WEEK:</label>
              <select
                id="np-week-select"
                value={selectedWeekKey}
                onChange={(e) => setSelectedWeekKey(e.target.value)}
                style={{ maxWidth: '20rem' }}
              >
                <option value="">This Week</option>
                {weeks.map((w) => (
                  <option key={w.key} value={w.key}>{w.label}</option>
                ))}
              </select>
            </div>
          )}

          {has_season_preview && (
            <div style={{ marginTop: '0.75rem' }}>
              <button
                className="cta"
                onClick={() => setShowPreview(true)}
                style={{ fontSize: '1.0rem' }}
              >
                VIEW {dateline?.split(' ')[0]} SEASON PREVIEW
              </button>
            </div>
          )}
          {show_preview_in_news && <SeasonPreviewInline />}
          <div className="np-masthead-rule" />
        </header>

        {lead && <Article story={lead} isLead onReadMore={setReadMoreStory} />}

        {pairs.map((pair, pairIndex) => {
          if (pair.length === 2) {
            const isALayout = pairIndex % 2 === 0;
            return (
              <div key={pairIndex} className={`np-pair np-pair--${isALayout ? 'a' : 'b'}`}>
                <div className={isALayout ? 'np-pair-wide' : 'np-pair-narrow'}>
                  <Article story={pair[0]} isLead={false} onReadMore={setReadMoreStory} />
                </div>
                <div className={isALayout ? 'np-pair-narrow' : 'np-pair-wide'}>
                  <Article story={pair[1]} isLead={false} onReadMore={setReadMoreStory} />
                </div>
              </div>
            );
          }
          return (
            <div key={pairIndex} className="np-solo">
              <Article story={pair[0]} isLead={false} onReadMore={setReadMoreStory} />
            </div>
          );
        })}

        <footer className="np-footer">
          ALL STORIES GENERATED — FOR IN-GAME USE ONLY — NMANAGER CUP SERIES SIMULATION
        </footer>
      </div>
    </div>
  );
}
