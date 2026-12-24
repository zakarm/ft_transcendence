import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import { characterOf } from '@/lib/game/characters';
import { formatDay, formatShare, type Opponent, type PlayerStatistics } from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';
import { t } from '@/lib/text';
import styles from './styles.module.css';

const roles = ['nemesis', 'rival', 'favourite'] as const;

const profileOf = ({ username }: Opponent) => `/profile/${encodeURIComponent(username)}`;

export default function Opponents({ data: { opponents, rivals } }: { data: PlayerStatistics }) {
  const timeZone = useTimeZone();
  if (opponents.length === 0)
    return (
      <section className="panel">
        <p className="empty">{t('stats.opponents.empty')}</p>
      </section>
    );

  const most = Math.max(...opponents.flatMap(({ wins, losses }) => [wins, losses]));
  const bar = (count: number, look: string) => (
    <span className={look} style={{ '--part': `${(100 * count) / most}%` } as React.CSSProperties}>
      {count}
    </span>
  );

  return (
    <div className={styles.grid}>
      <ul className={styles.rivals}>
        {roles.map((role) => {
          const opponent = opponents.find(({ username }) => username === rivals[role]);
          if (!opponent) return null;
          const character = characterOf(opponent.character);
          return (
            <li key={role} style={{ '--tone': character?.color } as React.CSSProperties}>
              <Avatar className={styles.portrait} src={character?.image ?? opponent.image_url} />
              <Link href={profileOf(opponent)}>
                <span className="honor">{t(`stats.opponents.${role}`)}</span>
                <strong className="truncate">{opponent.username}</strong>
                <span>{t('stats.opponents.score', { wins: opponent.wins, losses: opponent.losses })}</span>
              </Link>
            </li>
          );
        })}
      </ul>
      <section className={`panel ${styles.full}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('stats.opponents.each')}</h2>
        </div>
        <table className={`${styles.table} ${styles.opponents}`}>
          <thead>
            <tr>
              <th scope="col">{t('stats.opponents.opponent')}</th>
              <th scope="col" className={styles.lostHead}>
                {t('stats.opponents.lost')}
              </th>
              <th scope="col" className={styles.wonHead}>
                {t('stats.opponents.won')}
              </th>
              <th scope="col">{t('stats.opponents.rate')}</th>
              <th scope="col" className={styles.wide}>
                {t('stats.opponents.points')}
              </th>
              <th scope="col" className={styles.wide}>
                {t('stats.opponents.last')}
              </th>
            </tr>
          </thead>
          <tbody>
            {opponents.map((opponent) => (
              <tr key={opponent.username}>
                <th scope="row">
                  <Link href={profileOf(opponent)} className={styles.player}>
                    <Avatar src={opponent.image_url} width={34} height={34} />
                    <span className="truncate">{opponent.username}</span>
                  </Link>
                </th>
                <td className={styles.lostCell}>{bar(opponent.losses, styles.lostBar)}</td>
                <td className={styles.wonCell}>{bar(opponent.wins, styles.wonBar)}</td>
                <td className={styles.strong}>{formatShare(Math.round(opponent.win_rate))}</td>
                <td className={styles.wide}>
                  {opponent.points_for}–{opponent.points_against}
                </td>
                <td className={styles.wide}>{formatDay(opponent.last_played, timeZone)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
