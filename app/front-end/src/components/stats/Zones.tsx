import { formatShare } from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './stats.module.css';

interface Props {
  title: string;
  /** Five counts, from the player's left hand to their right. */
  counts: number[];
  conceded?: boolean;
}

export const places = [
  'stats.style.left',
  'stats.style.leftOfMiddle',
  'stats.style.middle',
  'stats.style.rightOfMiddle',
  'stats.style.right',
] as const;

/** How often the ball came to each fifth of the paddle, or got past each fifth of the goal. */
export default function Zones({ title, counts, conceded = false }: Props) {
  const total = counts.reduce((sum, count) => sum + count, 0);
  const most = Math.max(...counts, 1);

  return (
    <figure className={`${styles.zones} ${conceded ? styles.conceded : ''}`}>
      <figcaption>{title}</figcaption>
      {/* The sides are those of the paddle, in every language */}
      <ol dir="ltr">
        {counts.map((count, index) => {
          const share = formatShare(total ? Math.round((100 * count) / total) : 0);
          return (
            <li
              key={index}
              style={{ '--part': `${(100 * count) / most}%` } as React.CSSProperties}
              title={t('stats.style.zone', { place: t(places[index]), count, share })}
            >
              <b className="visually-hidden">{t('stats.style.zone', { place: t(places[index]), count, share })}</b>
              <span aria-hidden>{share}</span>
            </li>
          );
        })}
      </ol>
      <div className={styles.ends} dir="ltr" aria-hidden>
        <span>{t(places[0])}</span>
        <span>{t(places[2])}</span>
        <span>{t(places[4])}</span>
      </div>
    </figure>
  );
}
