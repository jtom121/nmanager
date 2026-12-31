import React from 'react';

const SITE = 'https://jtom121.github.io/nmanager/';

/** Whose game this is and where the real one lives (Welcome screen and Settings). */
export default function OwnerNotice() {
  return (
    <p className="muted" style={{ fontSize: '0.85rem' }}>
      NManager © 2026 jtom121. All rights reserved. It&apos;s always free to play at{' '}
      <a href={SITE} target="_blank" rel="noreferrer">jtom121.github.io/nmanager</a>. If you paid for it, somebody
      else took your money. NManager is a fan-made game and isn&apos;t affiliated with or endorsed by NASCAR.
    </p>
  );
}
