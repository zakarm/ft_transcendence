import { useCallback, useEffect, useRef, useState } from 'react';
import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import api from '@/lib/api';
import type { Message } from '@/lib/friends';
import { fromServer } from '@/lib/serverWords';
import { t } from '@/lib/text';

interface SavedMessage {
  messages_id: number;
  sender: string;
  receiver: string;
  message_content: string;
  message_date: string;
}

/** All the messages of the player, oldest first, and a way to send one. */
export default function useMessages() {
  const socket = useRef<WebSocket | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);

  useEffect(() => {
    let isOpen = true;
    api<{ messages: SavedMessage[] }>('messages').then(({ data }) => {
      if (!isOpen || !data) return;
      const saved = data.messages
        .map(({ messages_id, message_content, message_date, sender, receiver }) => ({
          message_id: messages_id,
          message: message_content,
          timestamp: message_date,
          sender,
          receiver,
        }))
        .reverse();
      // Keep the messages that arrived while these were loading
      setMessages((live) => [
        ...saved,
        ...live.filter((message) => !saved.some(({ message_id }) => message_id === message.message_id)),
      ]);
    });

    const current = new WebSocket(
      `${process.env.NEXT_PUBLIC_BACKEND_WS_HOST}/ws/chat/lobby?token=${Cookies.get('access')}`,
    );
    current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.error) return void toast.error(fromServer(data.error));
      setMessages((known) =>
        known.some(({ message_id }) => message_id === data.message_id) ? known : [...known, data],
      );
    };
    socket.current = current;
    return () => {
      isOpen = false;
      current.close();
    };
  }, []);

  /** Says whether it went out. The message itself comes back over the socket. */
  const send = useCallback((receiver: string, message: string) => {
    if (socket.current?.readyState !== WebSocket.OPEN) {
      toast.error(t('chat.disconnected'));
      return false;
    }
    socket.current.send(JSON.stringify({ receiver, message }));
    return true;
  }, []);

  return { messages, send };
}
