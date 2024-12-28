'use client';

import { createContext, useContext } from 'react';
import { languages, type Language } from '@/lib/languages';
import { translator, type Texts, type TextKey, type Values, type Translate } from '@/lib/translate';

export type { TextKey } from '@/lib/translate';

interface Speech {
  language: Language;
  translate: Translate;
  has: (key: string) => boolean;
}

export const Speech = createContext<Speech | null>(null);

/** A browser shows one language, until the page loads again. */
let spoken: Speech | null = null;

const isServer = typeof window === 'undefined';

/** On the server, the language belongs to the visitor whose page is being rendered. */
function speech(): Speech {
  // The server only calls this while it renders, where a context can be read anywhere
  const current = isServer ? useContext(Speech) : spoken;
  if (!current) throw new Error('t() was called outside of a page. Call it while rendering, not when a file loads.');
  return current;
}

/**
 * The words of the interface, from src/text, in the language of the visitor. Call it while rendering or in answer
 * to an event, never at the top of a file. Server components use await getText() from lib/serverText.ts.
 */
export const t = (key: TextKey, values?: Values) => speech().translate(key, values);

/** Whether there are words with this key, for keys that come from the server. */
export const hasText = (key: string) => speech().has(key);

export const currentLanguage = () => speech().language;

/** For the dates and numbers of Intl. */
export const currentLocale = () => languages[speech().language].locale;

export const isRightToLeft = () => languages[speech().language].direction === 'rtl';

/** Starts a language. In the browser, everything that is not a component speaks it too. */
export function startSpeech(language: Language, texts: Texts): Speech {
  const has = (key: string) => typeof key.split('.').reduce<any>((group, part) => group?.[part], texts) === 'string';
  const started = { language, translate: translator(language, texts), has };
  if (!isServer) spoken = started;
  return started;
}
