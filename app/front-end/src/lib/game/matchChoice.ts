import { useEffect, useState } from 'react';
import { ArenaId, CharacterId, Style, arenaIds, characterIds, styles } from './arsenal';

/** How this player likes their matches. It is kept in this browser. */
export interface MatchChoice {
  style: Style;
  /** Null for a different one every time. */
  arena: ArenaId | null;
  /** Null for a different one every time. */
  character: CharacterId | null;
}

const key = 'match-choice';
const defaults: MatchChoice = { style: 'arcade', arena: null, character: null };

export function getMatchChoice(): MatchChoice {
  try {
    const { style, arena, character } = JSON.parse(localStorage.getItem(key) ?? '{}');
    return {
      style: styles.includes(style) ? style : defaults.style,
      arena: arenaIds.includes(arena) ? arena : null,
      character: characterIds.includes(character) ? character : null,
    };
  } catch {
    return defaults;
  }
}

export function setMatchChoice(change: Partial<MatchChoice>) {
  try {
    localStorage.setItem(key, JSON.stringify({ ...getMatchChoice(), ...change }));
  } catch {
    // Private windows can refuse to store. The next match then uses the defaults.
  }
}

export function useMatchChoice() {
  const [choice, setChoice] = useState(defaults);
  useEffect(() => setChoice(getMatchChoice()), []);
  const change = (next: Partial<MatchChoice>) => {
    setMatchChoice(next);
    setChoice((old) => ({ ...old, ...next }));
  };
  return [choice, change] as const;
}

/** For the address of a socket that finds or opens a match. */
export function matchChoiceQuery() {
  const { style, arena, character } = getMatchChoice();
  return new URLSearchParams({ style, ...(arena && { arena }), ...(character && { character }) }).toString();
}
