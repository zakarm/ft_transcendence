import type { AchievementType } from '@/lib/achievements';
import type { ArenaId, CharacterId, Style } from '@/lib/game/arsenal';
import type { Rank } from '@/lib/ranks';
import { statisticsPath } from '@/lib/stats';

/* The answers of the back end's "career" app. */

export interface Ladder {
  game: 'pong' | 'hockey';
  /** Null before the first ranked match. */
  crest: Rank | null;
  /** On the leaderboard. */
  position: number | null;
  level?: number;
  rating?: number | null;
  best_rating?: number | null;
}

export interface Badge {
  name: string;
  type: AchievementType;
  unlocked: boolean;
  date: string | null;
  /** Progress towards the target. Null for one-time feats, and on the profile of somebody else. */
  value: number | null;
  target: number | null;
  /** Percent of the players who have it. */
  share: number;
}

export interface Career {
  username: string;
  ranks: Ladder[];
  badges: Badge[];
}

export const games = ['pong', 'four', 'hockey'] as const;
export const matchModes = ['online', 'private', 'tournament', 'computer'] as const;
export const results = ['won', 'lost'] as const;

export const tabs = ['overview', 'matches', 'statistics', 'badges'] as const;
export type CareerTab = (typeof tabs)[number];

/** The tab that an address asks for. */
export const tabOf = (wanted: string | null | undefined): CareerTab => tabs.find((tab) => tab === wanted) ?? 'overview';

export interface CareerMatch {
  match_id: number;
  game: (typeof games)[number];
  mode: (typeof matchModes)[number];
  level: 'easy' | 'medium' | 'hard' | null;
  arena: ArenaId | null;
  style: Style | null;
  date: string;
  seconds: number | null;
  ended_by: string | null;
  tournament: { name: string; round: string } | null;
  won: boolean;
  score: number;
  /** Only in matches of more than two. */
  place: number | null;
  character: CharacterId | null;
  experience: number | null;
  /** Before and after. */
  rating: [number, number] | null;
  others: {
    name: string;
    /** Null for the computer and for deleted accounts. */
    username: string | null;
    image_url: string | null;
    is_computer: boolean;
    is_winner: boolean;
    score: number;
    place: number | null;
  }[];
}

export interface CareerMatches {
  matches: CareerMatch[];
  /** Ask for the matches before this one to see older ones. Null when there are none. */
  next: number | null;
  /** Only with the first matches. */
  totals: { played: number; wins: number; seconds: number } | null;
}

/** Of the player who is signed in, without a name. */
export const careerPath = (player: string | null, rest = '') =>
  `career/${player === null ? 'me' : `players/${encodeURIComponent(player)}`}${rest}`;

/** What one tab shows, to ask for it before the page arrives. */
export const tabPaths = (tab: CareerTab, player: string | null, timeZone: string): string[] =>
  ({
    overview: [statisticsPath(timeZone, player), careerPath(player, '/matches')],
    matches: [careerPath(player, '/matches')],
    statistics: [statisticsPath(timeZone, player)],
    badges: [],
  })[tab];
