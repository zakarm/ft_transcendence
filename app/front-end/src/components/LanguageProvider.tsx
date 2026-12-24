'use client';

import { useState } from 'react';
import ThemeProvider from 'react-bootstrap/ThemeProvider';
import { languages, type Language } from '@/lib/languages';
import { Speech, startSpeech } from '@/lib/text';
import type { Texts } from '@/lib/translate';

interface Props {
  language: Language;
  texts: Texts;
  children: React.ReactNode;
}

/** Gives the page its language. The root layout sends the words, so that a visitor only downloads their own. */
export default function LanguageProvider({ language, texts, children }: Props) {
  // Another language loads the page again, so the first one stays
  const [speech] = useState(() => startSpeech(language, texts));
  return (
    <Speech.Provider value={speech}>
      <ThemeProvider dir={languages[language].direction}>{children}</ThemeProvider>
    </Speech.Provider>
  );
}
