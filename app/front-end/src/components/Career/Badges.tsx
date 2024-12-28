import Meter from '@/components/Meter/Meter';
import { type AchievementName, achievementText, badgeImages, isAchievement } from '@/lib/achievements';
import type { Badge } from '@/lib/career';
import { formatDay, formatNumber } from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';
import { t } from '@/lib/text';
import styles from './Badges.module.css';

type KnownBadge = Badge & { name: AchievementName };

export const isKnown = (badge: Badge): badge is KnownBadge => isAchievement(badge.name);

const progressOf = ({ value, target }: Badge) => (value !== null && target ? value / target : -1);

/** Every badge, also those the player doesn't have yet, and how rare they are. */
export default function Badges({ badges }: { badges: Badge[] }) {
  const known = badges.filter(isKnown);
  const unlocked = known.filter((badge) => badge.unlocked);
  const locked = known.filter((badge) => !badge.unlocked).sort((one, other) => progressOf(other) - progressOf(one));
  // One that is complete arrives after the next match
  const closest = locked.find((badge) => progressOf(badge) >= 0 && progressOf(badge) < 1);

  return (
    <>
      <section className={`panel gilded crowned ${styles.progress}`}>
        <strong className="honor">{t('career.badge.short', { count: unlocked.length, total: known.length })}</strong>
        <div>
          <Meter value={unlocked.length} max={known.length} label={t('career.tab.badges')} />
          {closest && (
            <p>
              {t('career.badge.closest', {
                name: achievementText(closest.name).title,
                value: formatNumber(closest.value),
                target: formatNumber(closest.target),
              })}
            </p>
          )}
          {!locked.length && <p>{t('career.badge.complete')}</p>}
        </div>
      </section>
      <ul className={styles.grid}>
        {[...unlocked, ...locked].map((badge) => (
          <Card key={badge.name} badge={badge} />
        ))}
      </ul>
    </>
  );
}

function Card({ badge: { name, unlocked, date, value, target, share } }: { badge: KnownBadge }) {
  const timeZone = useTimeZone();
  const { title, description } = achievementText(name);

  return (
    <li className={`panel ${styles.card} ${unlocked ? `gilded ${styles.unlocked}` : styles.locked}`}>
      <img src={badgeImages[name]} alt="" width={84} height={92} />
      <h2>{title}</h2>
      <p>{description}</p>
      <div className={styles.state}>
        {!unlocked && target !== null && value !== null ? (
          <>
            <span className={styles.bar} style={{ '--part': `${(100 * value) / target}%` } as React.CSSProperties} />
            {t('career.badge.progress', { value: formatNumber(value), target: formatNumber(target) })}
          </>
        ) : unlocked && date ? (
          <span className="honor">{t('career.badge.unlocked', { date: formatDay(date, timeZone) })}</span>
        ) : (
          !unlocked && t('career.badge.locked')
        )}
        <small>
          {share > 0 ? t('career.badge.share', { share: formatNumber(share) }) : t('career.badge.shareNone')}
        </small>
      </div>
    </li>
  );
}
