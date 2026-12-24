'use client';

import { useEffect, useState } from 'react';
import { onAnnounce } from '@/lib/announce';

const KEEP_MS = 4000;

/** What announce() says, for screen readers only. It is always there, because they miss a region that arrives with its text. */
export default function Announcer() {
  const [messages, setMessages] = useState<{ id: number; text: string }[]>([]);

  useEffect(() => {
    let count = 0;
    const timers = new Set<ReturnType<typeof setTimeout>>();
    const stop = onAnnounce((text) => {
      const id = count++;
      setMessages((old) => [...old, { id, text }]);
      const timer = setTimeout(() => {
        timers.delete(timer);
        setMessages((old) => old.filter((message) => message.id !== id));
      }, KEEP_MS);
      timers.add(timer);
    });
    return () => {
      stop();
      timers.forEach(clearTimeout);
    };
  }, []);

  return (
    <div className="visually-hidden" role="log" aria-live="polite" aria-relevant="additions">
      {messages.map(({ id, text }) => (
        <p key={id}>{text}</p>
      ))}
    </div>
  );
}
