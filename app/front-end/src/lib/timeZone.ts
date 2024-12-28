'use client';

import { useContext, useSyncExternalStore } from 'react';
import Cookies from 'js-cookie';
import { ServerAnswers } from '@/lib/serverAnswers';

const browserZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
const never = () => () => {};

/** Tells the server which time zone to write the next page in. */
export const rememberTimeZone = () =>
  Cookies.set('timezone', browserZone(), { path: '/', expires: 365, sameSite: 'lax' });

/**
 * The zone to write dates in. A page from the server starts with the zone that the server knew, so that both write
 * the same, and changes when the browser is somewhere else.
 */
export function useTimeZone() {
  const sent = useContext(ServerAnswers)?.timeZone;
  return useSyncExternalStore(never, browserZone, () => sent ?? 'UTC');
}
