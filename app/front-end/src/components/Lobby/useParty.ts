import { useCallback, useEffect, useRef, useState } from 'react';
import Cookies from 'js-cookie';
import { getMatchChoice } from '@/lib/game/matchChoice';
import type { Party, PartyMessage, Problem } from '@/lib/party';

interface Handlers {
  onLaunch: (link: string) => void;
  onProblem: (problem: Problem) => void;
}

/**
 * The player's party, for as long as the lobby is open. "invitation" is the party to join, a new object for
 * every invitation that the player accepts. The connection comes back by itself, except after the player opened the lobby in another tab.
 */
export default function useParty(invitation: { id: string } | null, handlers: Handlers) {
  const [party, setParty] = useState<Party | null>(null);
  const [status, setStatus] = useState<'connecting' | 'open' | 'lost' | 'moved'>('connecting');
  const [attempt, setAttempt] = useState(0);
  const socket = useRef<WebSocket | null>(null);
  const latest = useRef(handlers);
  latest.current = handlers;
  const wanted = useRef<string | null>(null);
  const answered = useRef<object | null>(null);

  useEffect(() => {
    // An invitation is answered once. After that the server knows the player's party.
    if (invitation && invitation !== answered.current) wanted.current = invitation.id;
    answered.current = invitation;

    let current: WebSocket;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    let failures = 0;

    const connect = () => {
      timer = undefined;
      const { character } = getMatchChoice();
      const query = new URLSearchParams({
        token: Cookies.get('access') ?? '',
        ...(character && { character }),
        ...(wanted.current && { party: wanted.current }),
      });
      current = new WebSocket(`${process.env.NEXT_PUBLIC_BACKEND_WS_HOST}/ws/party/?${query}`);
      socket.current = current;
      current.onmessage = ({ data }) => {
        const message: PartyMessage = JSON.parse(data).message;
        if (message.action === 'party') {
          wanted.current = null;
          failures = 0;
          setParty(message);
          setStatus('open');
        } else if (message.action === 'problem') latest.current.onProblem(message.problem);
        else if (message.action === 'launch') latest.current.onLaunch(message.link);
        else if (message.action === 'moved') {
          stopped = true;
          setParty(null);
          setStatus('moved');
        }
      };
      current.onclose = () => {
        if (stopped) return;
        setParty(null);
        setStatus('lost');
        // A tab in the background waits until it is looked at, so it doesn't keep the server awake
        if (document.visibilityState === 'visible')
          timer = setTimeout(connect, Math.min(1000 * 2 ** failures++, 30_000));
      };
    };

    const onVisible = () => {
      if (document.visibilityState !== 'visible' || stopped || timer !== undefined) return;
      if (current.readyState === WebSocket.CLOSED) connect();
    };

    connect();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      stopped = true;
      document.removeEventListener('visibilitychange', onVisible);
      clearTimeout(timer);
      current.close();
      socket.current = null;
    };
  }, [invitation, attempt]);

  const send = useCallback((message: Record<string, unknown>) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(message));
  }, []);

  /** Takes the lobby back from another tab. */
  const retry = useCallback(() => {
    setStatus('connecting');
    setAttempt((count) => count + 1);
  }, []);

  return { party, status, send, retry };
}
