'use client';
import { fromServer } from '@/lib/serverWords';
import { useEffect, useState } from 'react';
import { toast } from 'react-toastify';
import { useRouter } from 'next/navigation';
import useMatchMessages from '@/lib/game/messages';

/* Connects to a match. Without an address, it waits for one. */
const useWebSocket = (url: string | null) => {
  const router = useRouter();
  const [webSocket, setWebSocket] = useState<WebSocket | null>(null);
  const [isLost, setIsLost] = useState(false);
  const { handleMessage, setGameState, ...match } = useMatchMessages();

  useEffect(() => {
    setIsLost(false);
    setGameState('lobby');
    if (!url) return;
    const ws = new WebSocket(url);
    let isOver = false;

    ws.onmessage = (event) => {
      const { message } = JSON.parse(event.data);
      if (message.action === 'end_game' || message.action === 'missed') isOver = true;
      // A rematch
      else if (message.action === 'connection_ack') isOver = false;
      if (message.action === 'error') {
        isOver = true;
        router.push('/game');
        toast.error(fromServer(message.error));
      }
      handleMessage(message);
    };
    ws.onclose = () => {
      if (!isOver) setIsLost(true);
    };

    setWebSocket(ws);

    return () => {
      isOver = true;
      ws.close();
    };
  }, [url]);

  return { webSocket, isLost, ...match };
};

export default useWebSocket;
