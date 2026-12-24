'use client';

import { useEffect, useState } from 'react';
import { MdContrast } from 'react-icons/md';
import { contrastIsHigh, setPreferences, usePreferences } from '@/lib/preferences';
import { t } from '@/lib/text';

/** High contrast on or off, for pages that are open before anybody can reach the settings. */
export default function ContrastToggle() {
  const preferences = usePreferences();
  // The server doesn't know what this device prefers
  const [isHigh, setIsHigh] = useState(false);
  useEffect(() => setIsHigh(contrastIsHigh()), [preferences]);

  return (
    <button
      type="button"
      className="icon-button"
      aria-label={t('access.contrast')}
      aria-pressed={isHigh}
      title={t('access.contrast')}
      onClick={() => setPreferences({ contrast: isHigh ? 'standard' : 'high' })}
    >
      <MdContrast aria-hidden />
    </button>
  );
}
