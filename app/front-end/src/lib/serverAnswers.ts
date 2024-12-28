'use client';

import { createContext } from 'react';

export interface ServerAnswer {
  status: number;
  data: unknown;
}

export interface SentAnswers {
  /** Who they are for. Another player can sign in while the browser still has this page. */
  userId: number;
  timeZone: string;
  answers: Record<string, ServerAnswer>;
}

/** What the server loaded for this page, by path. Null when the browser has to load it. */
export const ServerAnswers = createContext<SentAnswers | null>(null);
