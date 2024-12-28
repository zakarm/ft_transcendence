/** Where this device keeps the player's preferences, in localStorage. */
export const preferencesKey = 'preferences';

/** Runs before the first paint, so that a page never starts with motion, colors or a text size the player changed. */
export const motionScript = `(function () {
  var kept = {};
  try {
    kept = JSON.parse(localStorage.getItem('${preferencesKey}') || '{}');
  } catch (error) {}
  var page = document.documentElement;
  var still = kept.motion === 'reduced' ||
    (kept.motion !== 'full' && matchMedia('(prefers-reduced-motion: reduce)').matches);
  var strong = kept.contrast === 'high' ||
    (kept.contrast !== 'standard' && matchMedia('(prefers-contrast: more)').matches);
  page.dataset.motion = still ? 'reduced' : 'full';
  page.dataset.contrast = strong ? 'high' : 'standard';
  if (kept.textSize > 100) {
    page.style.fontSize = kept.textSize + '%';
    page.dataset.text = 'large';
  }
})()`;
