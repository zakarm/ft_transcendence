import type { ArenaId, CharacterId, Style } from '@/lib/game/arsenal';
import { currentLocale, t } from '@/lib/text';

/* The answers of the back end's "stats" app, and how to write their numbers. */

export interface MatchLine {
  match_id: number;
  won: boolean;
  score: number;
  opponent_score: number;
  opponent: string | null;
  opponent_image: string | null;
}

/** One match, told from the side of the player whose history it is. */
export interface MatchRow {
  match_id: number;
  /** Null when the account is gone. */
  opponent: string | null;
  opponent_image: string | null;
  /** The computer has no profile. */
  is_computer?: boolean;
  score: number;
  opponent_score: number;
  result: 'WIN' | 'LOSS';
  date: string;
}

export interface Streak {
  /** Below 0 for losses in a row. */
  current: number;
  best: number;
  worst: number;
}

export interface Best {
  value: number;
  match_id: number;
  opponent: string | null;
  opponent_image: string | null;
  date: string;
}

export interface Play {
  matches: number;
  points: number;
  points_won_rate: number | null;
  hits: number;
  hits_per_match: number;
  average_rally: number | null;
  average_rally_seconds: number | null;
  long_rallies: number;
  long_rallies_won_rate: number | null;
  winners: number;
  winners_rate: number | null;
  openings: number;
  openings_returned_rate: number | null;
  late_touches: number;
  average_top_speed: number | null;
  distance: number;
  distance_per_match: number;
  pauses: number;
  disconnects: number;
  hit_zones: number[] | null;
  conceded_zones: number[] | null;
}

export interface Tournaments {
  played: number;
  semi_finals: number;
  finals: number;
  won: number;
}

export interface Rivals {
  rival: string | null;
  favourite: string | null;
  nemesis: string | null;
}

export interface Highlights {
  form: MatchLine[];
  results: { played: number; wins: number };
  streak: Streak;
  this_week: { played: number; wins: number };
  play: Play | null;
  records: Record<'longest_rally_won' | 'top_ball_speed' | 'fastest_win' | 'biggest_comeback', Best | null>;
  rivals: Rivals;
  tournaments: Tournaments;
}

export interface Opponent {
  username: string;
  image_url: string | null;
  played: number;
  wins: number;
  losses: number;
  win_rate: number;
  points_for: number;
  points_against: number;
  last_played: string;
  /** Whom they play as most often. */
  character: CharacterId | null;
}

export interface Split<T> {
  name: T;
  played: number;
  wins: number;
  win_rate: number;
}

export type RecordName =
  | 'longest_rally_won'
  | 'top_ball_speed'
  | 'fastest_win'
  | 'longest_match'
  | 'biggest_comeback'
  | 'best_run'
  | 'fastest_point'
  | 'most_hits'
  | 'most_distance';

export interface PlayerStatistics {
  username: string;
  image_url: string | null;
  results: {
    played: number;
    wins: number;
    losses: number;
    win_rate: number | null;
    seconds: number;
    average_seconds: number | null;
    points_for: number;
    points_against: number;
    average_score: number | null;
    average_conceded: number | null;
    shutouts: number;
    close: number;
    close_wins: number;
    forfeit_wins: number;
    forfeit_losses: number;
    experience: number;
    streak: Streak;
  };
  play: Play | null;
  pressure: {
    behind: number;
    comebacks: number;
    ahead: number;
    leads_kept: number;
    scored_first: number;
    scored_first_win_rate: number | null;
    conceded_first: number;
    conceded_first_win_rate: number | null;
    match_points: number;
    match_points_won: number;
    match_points_saved: number;
    best_run: number;
  } | null;
  averages: Record<
    | 'hits_per_match'
    | 'average_top_speed'
    | 'distance_per_match'
    | 'average_rally'
    | 'winners_rate'
    | 'openings_returned_rate',
    number | null
  >;
  records: Record<RecordName, Best | null>;
  form: MatchLine[];
  progress: {
    /** The win rate is that of the last ten matches at the time. */
    matches: { match_id: number; date: string; level: number | null; win_rate: number }[];
    ranks: { day: string; rank: number }[];
  };
  splits: {
    modes: Split<string>[];
    ball_speeds: Split<number>[];
    levels: Split<string>[];
    /** With the attacks used and the orbs caught in a match, on average. */
    characters: (Split<CharacterId> & { attacks: number | null; orbs: number | null })[];
    arenas: Split<ArenaId>[];
  };
  /** From the points of the last matches. */
  points: {
    matches: number;
    /** Each group starts at a number of hits and ends before the next one. */
    rallies: { from: number; played: number; won: number }[];
    /** The fastest ball of each point, in whole kilometres an hour. */
    speeds: { kmh: number; points: number }[];
  };
  activity: {
    from: string;
    to: string;
    days: Record<string, number>;
    /** Matches from Monday to Sunday, in blocks of three hours. */
    week: number[][];
    /** Seconds in each of the last weeks, by the day they start on. */
    time: { from: string; seconds: number }[];
  };
  opponents: Opponent[];
  rivals: Rivals;
  tournaments: Tournaments;
  matches: MatchRow[];
}

export interface Point {
  seat: 1 | 2;
  seconds: number;
  rally_seconds: number;
  hits: number;
  top_speed: number;
  z: number;
  last_hit: 1 | 2 | null;
}

/** One lost life in a match for four. */
export interface Goal {
  /** Who lost it. */
  seat: number;
  last_hit: number | null;
  lives: number;
  seconds: number;
  hits: number;
  top_speed: number;
}

export interface MatchSeat {
  seat: number;
  name: string;
  /** Null for the computer and for deleted accounts, like the name below. */
  user_id: number | null;
  username: string | null;
  image_url: string | null;
  is_computer: boolean;
  is_winner: boolean;
  score: number;
  hits: number;
  top_ball_speed: number | null;
  paddle_distance: number | null;
  pauses: number | null;
  disconnects: number | null;
  experience_gained: number | null;
  level_after: number | null;
  hit_zones: number[] | null;
  conceded_zones: number[] | null;
  /** These three only in the arcade style. */
  character: CharacterId | null;
  attacks: number | null;
  orbs: number | null;
  stats: {
    winners: number;
    longest_rally_won: number;
    long_rallies: number;
    long_rallies_won: number;
    openings: number;
    openings_missed: number;
    late_touches: number;
    best_run: number;
    biggest_lead: number;
    match_points: number;
    match_points_saved: number;
  } | null;
}

export interface MatchStatistics {
  match_id: number;
  game: string;
  mode: string;
  arena: ArenaId | null;
  style: Style | null;
  level: string | null;
  ball_speed: number | null;
  ended_by: 'score' | 'forfeit' | null;
  date: string;
  seconds: number;
  tournament: { name: string; round: string } | null;
  players: MatchSeat[];
  points: Point[];
  /** Only for more than two players: seats from first to last, and every lost life. */
  placing: number[] | null;
  goals: Goal[] | null;
  /** The second in which players gave up, by seat. */
  gave_up: Record<number, number> | null;
  longest_rally: number | null;
  top_ball_speed: number | null;
  lead_changes: number | null;
  head_to_head: Record<'1' | '2', number> | null;
}

export interface PlatformStatistics {
  matches: number;
  practice_matches: number;
  players: number;
  points: number;
  hits: number;
  records: Record<
    Exclude<RecordName, 'longest_match' | 'fastest_point'>,
    { value: number; match_id: number; username: string; image_url: string | null; date: string } | null
  >;
}

/** What to ask for a player's statistics. Without a name, your own. */
export function statisticsPath(timezone: string, player: string | null = null, mode = 'ranked', period = 'all') {
  const who = player ? `players/${encodeURIComponent(player)}` : 'me';
  return `statistics/${who}?${new URLSearchParams({ mode, period, timezone })}`;
}

/** What to ask for the figures on the home and profile pages. Without a name, your own. */
export const highlightsPath = (player?: string) =>
  `statistics/${player ? `players/${encodeURIComponent(player)}` : 'me'}/highlights`;

export const matchPath = (id: string) => `statistics/matches/${encodeURIComponent(id)}`;

export const profilePath = (player: string) => `profile/${encodeURIComponent(player)}`;

export const none = '–';

const formats: Partial<Record<string, Intl.NumberFormat>> = {};

/** In the language of the player, with at most one digit after the point, or exactly "digits". */
const write = (value: number, digits?: number) =>
  (formats[`${currentLocale()} ${digits}`] ??= new Intl.NumberFormat(currentLocale(), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits ?? 1,
  })).format(value);

export const formatNumber = (value: number | null | undefined) => (value == null ? none : write(value));

export const formatHits = (count: number | null | undefined) => (count == null ? none : t('stats.hits', { count }));

export const formatShare = (value: number | null | undefined) =>
  value == null ? none : t('unit.percent', { value: write(value) });

// The game's table is 10 units long, and a real one 2.74 m. Distances and speeds are told at real size.
const metres = 0.274;

export const formatSpeed = (value: number | null | undefined) =>
  value == null ? none : t('unit.speed', { value: write(value * metres * 3.6, 1) });

export const formatDistance = (value: number | null | undefined) => {
  if (value == null) return none;
  const length = value * metres;
  return length >= 1000
    ? t('unit.kilometres', { value: write(length / 1000, 1) })
    : t('unit.metres', { value: write(Math.round(length)) });
};

export const formatSeconds = (value: number | null | undefined) =>
  value == null ? none : t('unit.seconds', { value: write(value) });

/** 45 s, 2:05 or 3 h 20 min */
export function formatDuration(value: number | null | undefined) {
  if (value == null) return none;
  const seconds = Math.round(value);
  if (seconds < 60) return t('unit.seconds', { value: seconds });
  if (seconds < 3600) return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  const minutes = Math.round(seconds / 60);
  return t('unit.hours', { hours: Math.floor(minutes / 60), minutes: minutes % 60 });
}

/* The server writes dates too, so they need the zone of the player: see useTimeZone. */

export const formatDay = (value: string, timeZone: string, withYear = true) =>
  new Date(value).toLocaleDateString(currentLocale(), {
    month: 'short',
    day: 'numeric',
    year: withYear ? 'numeric' : undefined,
    timeZone,
  });

export const formatMoment = (value: string, timeZone: string, dateStyle: 'medium' | 'long' = 'long') =>
  new Date(value).toLocaleString(currentLocale(), { dateStyle, timeStyle: 'short', timeZone });
