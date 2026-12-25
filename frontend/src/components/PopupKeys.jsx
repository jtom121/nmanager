import { useEffect } from 'react';

// Esc and the browser's (or phone's) Back button close the popup on top,
// for every popup in the game: they all sit in a .modal-overlay, and
// pressing its close button (or the dark area around it) closes them.

const overlays = () => document.querySelectorAll('.modal-overlay');

function closeTop() {
  const all = overlays();
  const top = all[all.length - 1];
  if (!top) return false;
  const x = top.querySelector('.modal-close');
  if (x) x.click(); else top.click();
  return true;
}

export default function PopupKeys() {
  useEffect(() => {
    let open = false;        // a popup is showing, with a history entry of its own
    let ignoreNext = false;  // our own history.back()
    const mark = () => window.history.pushState({ ...(window.history.state || {}), nmPopup: true }, '');
    const check = () => {
      const now = overlays().length > 0;
      if (now === open) return;
      open = now;
      if (now) mark();
      // Closed some other way: take its history entry back out (unless the
      // popup sent the player to another page, which has its own).
      else if (window.history.state?.nmPopup) { ignoreNext = true; window.history.back(); }
    };
    const onPop = () => {
      if (ignoreNext) { ignoreNext = false; if (overlays().length) { open = true; mark(); } return; }
      if (!open) return;
      open = false;
      closeTop();
      // One that stays open (it was one popup over another, or it's busy)
      // needs an entry again.
      setTimeout(check, 0);
    };
    const onKey = (e) => {
      if (e.key === 'Escape' && !e.defaultPrevented && closeTop()) e.preventDefault();
    };
    const watch = new MutationObserver(check);
    watch.observe(document.body, { childList: true, subtree: true });
    window.addEventListener('popstate', onPop);
    window.addEventListener('keydown', onKey);
    return () => { watch.disconnect(); window.removeEventListener('popstate', onPop); window.removeEventListener('keydown', onKey); };
  }, []);
  return null;
}
