import { t } from '@/lib/text';

export type Tier = 'bronze' | 'silver' | 'gold' | 'platinum' | 'diamond' | 'master';

/** A place on the ladder of one game, from the back end's career/ranks.py. */
export interface Rank {
  tier: Tier;
  /** 3, then 2, then 1. Null for a master, which has none. */
  division: number | null;
  /** Percent of the way to the next one. Null when there is no higher one. */
  progress: number | null;
  next: { tier: Tier; division: number | null } | null;
}

/** Null before the first ranked match. */
export type Ranks = Record<'pong' | 'hockey', Rank | null>;

const numerals = ['', 'I', 'II', 'III'];

/** "Gold II" */
export const rankName = (rank: { tier: Tier; division: number | null } | null) =>
  rank
    ? t('rank.name', { tier: t(`rank.tier.${rank.tier}`), division: numerals[rank.division ?? 0] }).trim()
    : t('rank.none');
