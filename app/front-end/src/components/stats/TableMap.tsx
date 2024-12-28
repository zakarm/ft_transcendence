import { formatShare } from '@/lib/stats';
import { t } from '@/lib/text';
import { places } from './Zones';
import styles from './TableMap.module.css';

interface Props {
  /** Five counts each, from the player's left hand to their right. */
  hits: number[] | null;
  conceded: number[] | null;
}

const shareOf = (counts: number[]) => {
  const total = counts.reduce((sum, count) => sum + count, 0);
  return counts.map((count) => (total ? Math.round((100 * count) / total) : 0));
};

/** The table from above: where points get past the player on the far half, where they hit the ball on the near one. */
export default function TableMap({ hits, conceded }: Props) {
  const halves = [
    { title: t('stats.style.passed'), counts: conceded, look: styles.past },
    { title: t('stats.style.touched'), counts: hits, look: styles.hit },
  ];
  const lost = conceded && shareOf(conceded);
  const most = lost ? Math.max(...lost) : 0;

  return (
    <figure className={styles.map}>
      {/* The sides are those of the paddle, in every language */}
      <div className={styles.table} dir="ltr">
        {halves.map(({ title, counts, look }) => {
          const shares = shareOf(counts ?? [0, 0, 0, 0, 0]);
          const [lowest, highest] = [Math.min(...shares), Math.max(...shares)];
          // The difference between the fifths is what matters, so it takes up the whole range
          const heatOf = (share: number) => 24 + (66 * (share - lowest)) / (highest - lowest || 1);
          return (
            <ol key={title} className={look} aria-label={title}>
              {shares.map((share, index) => {
                const words = t('stats.style.zone', {
                  place: t(places[index]),
                  count: counts?.[index] ?? 0,
                  share: formatShare(share),
                });
                return (
                  <li key={index} style={{ '--heat': `${heatOf(share)}%` } as React.CSSProperties} title={words}>
                    <span className="visually-hidden">{words}</span>
                    <span aria-hidden>{formatShare(share)}</span>
                  </li>
                );
              })}
            </ol>
          );
        })}
      </div>
      <figcaption>
        <span className="legend">
          <span className="key lost">{halves[0].title}</span>
          <span className="key won">{halves[1].title}</span>
        </span>
        {lost && most > 0 && (
          <p>{t('stats.style.weakest', { place: t(places[lost.indexOf(most)]), share: formatShare(most) })}</p>
        )}
      </figcaption>
    </figure>
  );
}
