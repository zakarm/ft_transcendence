import Cookies from 'js-cookie';
import { clearPageData } from './pageData';
import { resetPreferences } from './preferences';

const session = ['access', 'refresh', 'csrftoken'];

/** Removes what the game saved in this browser. The player stays signed in unless `signOut` is set. */
export function clearDeviceData({ signOut = false } = {}) {
  Object.keys(Cookies.get())
    .filter((name) => signOut || !session.includes(name))
    .forEach((name) => Cookies.remove(name));
  resetPreferences();
  clearPageData();
}
