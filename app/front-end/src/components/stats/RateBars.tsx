import Avatar from '@/components/Avatar/Avatar';
import { formatShare } from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './RateBars.module.css';

export interface Rate {
  name: string;
  /** Percent. */
  rate: number | null;
  /** How many matches it is about. */
  played: number;
  image?: string;
}

/** Win rates, each with a mark at a half. Name the mark beside the title: "stats.half". */
export default function RateBars({ rates }: { rates: Rate[] }) {
  return (
    <ul className={styles.bars}>
      {rates.map(({ name, rate, played, image }) => (
        <li key={name}>
          {image && <Avatar src={image} width={32} height={32} />}
          <div className={styles.words}>
            <span>{name}</span>
            <span className={styles.rate}>
              <b>{formatShare(rate === null ? null : Math.round(rate))}</b> {t('stats.of', { count: played })}
            </span>
          </div>
          <span className={styles.bar} style={{ '--part': `${rate ?? 0}%` } as React.CSSProperties} aria-hidden />
        </li>
      ))}
    </ul>
  );
}
