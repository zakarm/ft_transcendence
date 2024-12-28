'use client';

import React, { createContext, useEffect, useState, ReactNode, useContext } from 'react';
import Cookies from 'js-cookie';
import { useSignedIn } from '@/lib/signedIn';

interface WebSocketContextValue {
  socket: WebSocket | null;
  /** How many times the connection opened. What changed before that has to be loaded again. */
  connections: number;
}

interface WebSocketProviderProps {
  children: ReactNode;
}

const WebSocketContext = createContext<WebSocketContextValue>({
  socket: null,
  connections: 0,
});

/** One connection for all the signed-in pages. It opens again when it is lost. */
export const WebSocketProvider: React.FC<WebSocketProviderProps> = ({ children }) => {
  const signedIn = useSignedIn();
  const [socket, setSocket] = useState<WebSocket | null>(null);
  const [connections, setConnections] = useState(0);

  useEffect(() => {
    if (!signedIn) return;
    let current: WebSocket;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let lost = false;
    let stopped = false;
    let attempts = 0;

    const connect = () => {
      timer = undefined;
      const access = Cookies.get('access');
      current = new WebSocket(`${process.env.NEXT_PUBLIC_BACKEND_WS_HOST}/ws/user_data?token=${access}`);
      current.addEventListener('open', () => {
        attempts = 0;
        setConnections((count) => count + 1);
        lost = false;
      });
      current.addEventListener('close', () => {
        if (stopped) return;
        lost = true;
        // A tab in the background waits until it is looked at, so it doesn't keep the server awake
        if (document.visibilityState === 'visible')
          timer = setTimeout(connect, Math.min(1000 * 2 ** attempts++, 30_000));
      });
      setSocket(current);
    };

    const onVisible = () => {
      if (
        document.visibilityState === 'visible' &&
        lost &&
        timer === undefined &&
        current.readyState === WebSocket.CLOSED
      )
        connect();
    };

    connect();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      stopped = true;
      document.removeEventListener('visibilitychange', onVisible);
      clearTimeout(timer);
      current.close();
      setSocket(null);
    };
  }, [signedIn]);

  return <WebSocketContext.Provider value={{ socket, connections }}>{children}</WebSocketContext.Provider>;
};

export const useGlobalContext = () => useContext(WebSocketContext);
