import React from 'react';
import OUTLINES from './trackOutlines.json';   // (drawn from OpenStreetMap data, \u00a9 OpenStreetMap contributors)

// The checkered start/finish line, square to the track.
function Finish({ at: [x, y, angle], width }) {
  const c = width / 4;
  return (
    <g transform={`translate(${x} ${y}) rotate(${angle})`}>
      <rect x={-c - 1} y={-width * 0.75 - 1} width={2 * c + 2} height={width * 1.5 + 2} fill="#111" />
      {[...Array(12)].map((_, i) => ((i + (i >> 1)) % 2 ? null : <rect key={i} x={(i % 2) * c - c} y={(i >> 1) * c - width * 0.75} width={c} height={c} fill="#fff" />))}
    </g>
  );
}

/**
 * A track's outline: one of the game's, or a picture someone uploaded in the
 * Editor. `outline` is {name} or {png}; `icon` is the small one-color kind.
 */
export function TrackOutline({ outline, icon, className = '' }) {
  // (the small one takes the heading color, like the game's own)
  if (outline?.png && icon) return <span className={`track-outline icon png ${className}`} style={{ WebkitMaskImage: `url(${outline.png})`, maskImage: `url(${outline.png})` }} aria-hidden="true" />;
  if (outline?.png) return <img className={`track-outline ${icon ? 'icon ' : ''}${className}`} src={outline.png} alt="" />;
  const shape = OUTLINES[outline?.name];
  if (!shape) return null;
  return (
    <svg className={`track-outline ${icon ? 'icon ' : ''}${className}`} viewBox="0 0 200 200" aria-hidden="true">
      {icon ? (
        <>
          <path d={shape.d} fill="none" stroke="currentColor" strokeWidth="10" strokeLinejoin="round" />
          <g transform={`translate(${shape.s[0]} ${shape.s[1]}) rotate(${shape.s[2]})`}><rect x="-4.5" y="-14" width="9" height="28" fill="#fff" stroke="var(--panel, #222)" strokeWidth="3" /></g>
        </>
      ) : (
        <>
          <path d={shape.d} fill="none" stroke="#f7f3e6" strokeWidth="10" strokeLinejoin="round" />
          <path d={shape.d} fill="none" stroke="#26262c" strokeWidth="6" strokeLinejoin="round" />
          <Finish at={shape.s} width={12} />
        </>
      )}
    </svg>
  );
}

/**
 * An uploaded PNG as an outline: shrunk to fit, and whatever isn't its
 * background drawn in the same off-white as the game's own, so a black line on
 * white (or on nothing) still shows up on a dark page.
 */
export function outlineFromFile(file) {
  return new Promise((resolve, reject) => {
    if (!file || file.type !== 'image/png') { reject(new Error('Pick a PNG image.')); return; }
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("That picture couldn't be read.")); };
    img.onload = () => {
      URL.revokeObjectURL(url);
      const read = document.createElement('canvas');
      const k = Math.min(1, 480 / Math.max(img.width, img.height));
      read.width = Math.max(1, Math.round(img.width * k)); read.height = Math.max(1, Math.round(img.height * k));
      const ctx = read.getContext('2d', { willReadFrequently: true });
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(img, 0, 0, read.width, read.height);
      const { width: w, height: h } = read;
      const pixels = ctx.getImageData(0, 0, w, h);
      const p = pixels.data;
      // The background: see-through if any corner is, else the corners' color.
      const corners = [0, w - 1, (h - 1) * w, h * w - 1].map((i) => i * 4);
      const clear = corners.some((i) => p[i + 3] < 40);
      const back = [0, 1, 2].map((c) => corners.map((i) => p[i + c]).sort((a, b) => a - b)[1]);
      let [x0, y0, x1, y1] = [w, h, -1, -1];
      for (let i = 0; i < p.length; i += 4) {
        const far = Math.hypot(p[i] - back[0], p[i + 1] - back[1], p[i + 2] - back[2]);
        const ink = clear ? p[i + 3] : Math.max(0, Math.min(255, (far - 40) * 3)) * (p[i + 3] / 255);
        p[i] = 247; p[i + 1] = 243; p[i + 2] = 230; p[i + 3] = ink;
        if (ink > 60) {
          const x = (i / 4) % w; const y = Math.floor(i / 4 / w);
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
      }
      if (x1 < 0) { reject(new Error('That picture is blank.')); return; }
      ctx.putImageData(pixels, 0, 0);
      // Centered in a square, with the same margin the game's own have.
      const size = 200;
      const out = document.createElement('canvas');
      out.width = size; out.height = size;
      const s = 176 / Math.max(x1 - x0 + 1, y1 - y0 + 1);
      const to = out.getContext('2d');
      to.imageSmoothingQuality = 'high';
      to.drawImage(read, x0, y0, x1 - x0 + 1, y1 - y0 + 1, (size - (x1 - x0 + 1) * s) / 2, (size - (y1 - y0 + 1) * s) / 2, (x1 - x0 + 1) * s, (y1 - y0 + 1) * s);
      resolve(out.toDataURL('image/png'));
    };
    img.src = url;
  });
}
