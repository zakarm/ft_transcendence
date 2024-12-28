import 'server-only';
import { cookies, headers } from 'next/headers';
import { backend } from '@/lib/backend';
import type { SentAnswers } from '@/lib/serverAnswers';
import ServerAnswersProvider from './ServerAnswersProvider';

/** How long a page waits for the back end. One that was asleep needs longer, and then the browser asks instead. */
const patience = 4_000;

/** Asks the back end as the player. Null when there is no good answer. */
export type Get = <T>(path: string) => Promise<T | null>;

interface Props {
  /** Asks for everything that the page shows first. The paths are those that the page gives to usePageData. */
  load: (get: Get, timeZone: string) => Promise<unknown>;
  children: React.ReactNode;
}

/** The player of a token that has not ended. The back end is the one that checks that it is genuine. */
function readPlayer(access: string | undefined): number | null {
  try {
    const { user_id, exp } = JSON.parse(Buffer.from(access!.split('.')[1], 'base64url').toString());
    return exp * 1000 > Date.now() ? Number(user_id) : null;
  } catch (error) {
    return null;
  }
}

async function readTimeZone(): Promise<string> {
  const timeZone = (await cookies()).get('timezone')?.value || 'UTC';
  try {
    new Intl.DateTimeFormat('en-US', { timeZone });
    return timeZone;
  } catch (error) {
    return 'UTC';
  }
}

async function loadAnswers(load: Props['load']): Promise<SentAnswers | null> {
  const access = (await cookies()).get('access')?.value;
  const userId = readPlayer(access);
  // Inside the app, links ask for the page without its HTML. The browser may already hold the data then.
  const isFirstPage = (await headers()).get('accept')?.includes('text/html');
  if (userId === null || !isFirstPage) return null;

  const timeZone = await readTimeZone();
  const answers: SentAnswers['answers'] = {};
  const signal = AbortSignal.timeout(patience);

  const get: Get = async (path) => {
    try {
      const response = await fetch(`${backend}/api/${path}`, {
        headers: { Authorization: `Bearer ${access}` },
        cache: 'no-store',
        signal,
      });
      const data = await response.json();
      if (response.ok) {
        answers[path] = { status: response.status, data };
        return data;
      }
      // "Not found" is an answer too. The browser can do more about an ended session or a server in trouble.
      if ([400, 403, 404, 410].includes(response.status)) answers[path] = { status: response.status, data: null };
    } catch (error) {
      // Too slow or not there: the browser asks again
    }
    return null;
  };

  await load(get, timeZone);
  return { userId, timeZone, answers };
}

/** Loads the data of a page on the server, so that it arrives with the page. */
export default async function ServerData({ load, children }: Props) {
  return <ServerAnswersProvider sent={await loadAnswers(load)}>{children}</ServerAnswersProvider>;
}
