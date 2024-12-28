import Cookies from 'js-cookie';

interface AccessToken {
  user_id: number;
  /** When the token ends, in seconds. */
  exp: number;
}

/** Renew this long before the token ends, so requests under way still work. */
const margin = 60_000;

/** What the access token says. The back end is the one that checks that it is genuine. */
export function readAccess(): AccessToken | null {
  try {
    const payload = Cookies.get('access')?.split('.')[1] ?? '';
    return JSON.parse(atob(payload.replace(/-/g, '+').replace(/_/g, '/')));
  } catch (error) {
    return null;
  }
}

/** Milliseconds until the token should be renewed. 0 when there is none or it is due. */
export function accessTimeLeft() {
  const token = readAccess();
  return token ? Math.max(0, token.exp * 1000 - Date.now() - margin) : 0;
}

const post = (path: string, body: object) =>
  fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': Cookies.get('csrftoken') || '' },
    body: JSON.stringify(body),
  });

/** Gets a new access token. False means that the player has to sign in, and it throws when the server can't be reached. */
export async function renewAccess() {
  const refresh = Cookies.get('refresh');
  if (!refresh) return false;
  const response = await post('refresh', { refresh });
  if (response.status >= 500) throw new Error('The server is not available');
  if (!response.ok) return false;
  const { access } = await response.json();
  Cookies.set('access', access, { path: '/' });
  return true;
}

/** Asks the back end whether it still accepts the access token. */
export async function accessIsAccepted() {
  const response = await post('verify', { token: Cookies.get('access') });
  if (response.status >= 500) throw new Error('The server is not available');
  return response.ok;
}
