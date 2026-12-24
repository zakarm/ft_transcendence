import {
  formatDistance,
  formatDuration,
  formatHits,
  formatNumber,
  formatSeconds,
  formatSpeed,
  type Best,
  type RecordName,
} from '@/lib/stats';
import Link from 'next/link';
import { t } from '@/lib/text';
import type { Figure } from './Figures';

const formats: Record<RecordName, (value: number) => string> = {
  longest_rally_won: formatHits,
  top_ball_speed: formatSpeed,
  fastest_win: formatDuration,
  longest_match: formatDuration,
  biggest_comeback: (count) => t('stats.pointsBehind', { count }),
  best_run: formatNumber,
  fastest_point: formatSeconds,
  most_hits: formatNumber,
  most_distance: formatDistance,
};

export const formatRecord = (name: RecordName, value: number) => formats[name](value);

/** A player's best, with a link to the match it happened in. */
export function recordFigure(name: RecordName, best: Best | null): Figure | null {
  return (
    best && {
      label: t(`stats.record.${name}`),
      value: <Link href={`/match/${best.match_id}`}>{formatRecord(name, best.value)}</Link>,
      note: best.opponent && t('stats.against', { name: best.opponent }),
    }
  );
}
