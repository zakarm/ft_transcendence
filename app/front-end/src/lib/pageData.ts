'use client';

import { useCallback, useContext, useEffect, useState } from 'react';
import api, { ApiResult } from '@/lib/api';
import { ServerAnswers, type SentAnswers, type ServerAnswer } from '@/lib/serverAnswers';
import { readAccess } from '@/lib/session';
import { useSignedIn } from '@/lib/signedIn';
import { serverUnreachable, sessionExpired } from '@/utils/notify';

interface PageState<T> {
  path: string;
  data: T | null;
  status: number;
}

/** An answer this recent is not asked for again. It covers the time between pointing at a link and opening it. */
const fresh = 5_000;

const answers = new Map<string, { data: unknown; at: number }>();
const pending = new Map<string, Promise<ApiResult<any>>>();

// Two players can use the same browser one after the other
const keyOf = (path: string) => `${readAccess()?.user_id} ${path}`;

const known = <T>(path: string): T | null => (answers.get(keyOf(path))?.data as T | undefined) ?? null;

/** Answers from the server that were already taken over. The browser can show the same page again much later. */
const taken = new WeakSet<ServerAnswer>();

function sentAnswer(sent: SentAnswers | null, path: string): ServerAnswer | null {
  const isServer = typeof window === 'undefined';
  return sent && (isServer || sent.userId === Number(readAccess()?.user_id)) ? sent.answers[path] ?? null : null;
}

/** What there is to show before asking. */
function firstState<T>(path: string, sent: SentAnswers | null): PageState<T> {
  const data = known<T>(path);
  const answer = data ? null : sentAnswer(sent, path);
  return { path, data: data ?? (answer?.data as T | undefined) ?? null, status: answer?.status ?? 200 };
}

function load<T>(path: string): Promise<ApiResult<T>> {
  const key = keyOf(path);
  const answer = answers.get(key);
  if (answer && Date.now() - answer.at < fresh)
    return Promise.resolve({ ok: true, status: 200, data: answer.data as T });

  let request = pending.get(key);
  if (!request) {
    request = api<T>(path).then((result) => {
      if (pending.get(key) === request) {
        pending.delete(key);
        if (result.ok) answers.set(key, { data: result.data, at: Date.now() });
      }
      return result;
    });
    pending.set(key, request);
  }
  return request;
}

/** Starts loading what a page needs before it opens. */
export const preload = (path: string) => void load(path);

/** Forgets everything, when the player leaves. */
export function clearPageData() {
  answers.clear();
  pending.clear();
}

/**
 * What a page shows, from the back end. A page that was opened before shows what it had at once, and changes when
 * the new answer comes in. A page from the server starts with what the server sent along, see ServerData.
 */
export default function usePageData<T>(path: string) {
  const sent = useContext(ServerAnswers);
  const signedIn = useSignedIn();
  const [state, setState] = useState<PageState<T>>(() => firstState(path, sent));

  const receive = useCallback(
    ({ ok, status, data }: ApiResult<T>) => {
      if (status === 401) sessionExpired();
      if (status === 0 || status >= 500) serverUnreachable();
      setState((last) => ({ path, status, data: ok ? data : last.path === path ? last.data : null }));
    },
    [path],
  );

  useEffect(() => {
    if (!signedIn) return;
    setState((last) => (last.path === path ? last : firstState(path, sent)));

    const answer = sentAnswer(sent, path);
    if (answer && !taken.has(answer)) {
      taken.add(answer);
      if (answer.data) answers.set(keyOf(path), { data: answer.data, at: Date.now() });
      return;
    }

    let current = true;
    load<T>(path).then((result) => current && receive(result));
    return () => {
      current = false;
    };
  }, [path, sent, signedIn, receive]);

  /** Asks again, after something changed. */
  const reload = useCallback(() => {
    const key = keyOf(path);
    answers.delete(key);
    pending.delete(key);
    return load<T>(path).then(receive);
  }, [path, receive]);

  const { data, status } = state.path === path ? state : firstState<T>(path, sent);
  return { data, status, failed: !data && status !== 200, reload };
}
