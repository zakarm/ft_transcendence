import Loader from '@/components/Loader/Loader';
import { Margins } from '@/components/stats/LastMatches';
import RateBars from '@/components/stats/RateBars';
import { achievementText, badgeImages } from '@/lib/achievements';
import { type Badge, type CareerMatches, careerPath } from '@/lib/career';
import { arenaText } from '@/lib/game/arsenal';
import { characterOf } from '@/lib/game/characters';
import usePageData from '@/lib/pageData';
import { formatDuration, formatShare, type PlayerStatistics, type Split, statisticsPath } from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';
import { t } from '@/lib/text';
import { isKnown } from './Badges';
import { TabLink } from './CareerTabs';
import MatchTable from './MatchTable';
import styles from './Overview.module.css';

interface Props {
  /** Null for the player who is signed in. */
  player: string | null;
  badges: Badge[];
  /** Your matches against somebody else. */
  duels?: { won: number; lost: number } | null;
}

export default function Overview({ player, badges, duels }: Props) {
  const { data, failed } = usePageData<PlayerStatistics>(statisticsPath(useTimeZone(), player));
  const { data: career, failed: careerFailed } = usePageData<CareerMatches>(careerPath(player, '/matches'));

  return (
    <div className={styles.grid}>
      <section className={`panel ${styles.wide}`} aria-labelledby="form">
        <h2 id="form" className="panel-title">
          {t('career.form')}
        </h2>
        {failed ? (
          <p className="empty">{t('stats.loadFailed')}</p>
        ) : !data ? (
          <Loader />
        ) : data.form.length === 0 ? (
          <p className="empty">{t('stats.lastMatches.empty')}</p>
        ) : (
          <Form data={data} duels={duels} />
        )}
      </section>

      <LatestBadges badges={badges} />

      <section className={`panel ${styles.wide}`}>
        <div className="panel-head">
          <h2 className="panel-title">{t('profile.latest')}</h2>
          <TabLink tab="matches">{t('career.allMatches')}</TabLink>
        </div>
        {careerFailed ? (
          <p className="empty">{t('career.loadFailed')}</p>
        ) : !career ? (
          <Loader />
        ) : career.matches.length === 0 ? (
          <p className="empty">{t('career.empty')}</p>
        ) : (
          <MatchTable matches={career.matches.slice(0, 6)} />
        )}
      </section>

      <section className="panel">
        <div className="panel-head">
          <h2 className="panel-title">{t('career.byCharacter')}</h2>
          <span className={styles.aside}>{t('stats.half')}</span>
        </div>
        {!data ? !failed && <Loader /> : <Choices splits={data.splits} />}
      </section>
    </div>
  );
}

function Form({ data: { form, results }, duels }: { data: PlayerStatistics; duels: Props['duels'] }) {
  const figures = [
    { label: t('stats.page.winRate'), value: formatShare(Math.round(results.win_rate ?? 0)) },
    { label: t('career.wonLost'), value: `${results.wins}–${results.losses}` },
    { label: t('stats.page.time'), value: formatDuration(results.seconds) },
    ...(duels && duels.won + duels.lost > 0
      ? [{ label: t('profile.duels'), value: `${duels.won}–${duels.lost}` }]
      : []),
  ];
  return (
    <div className={styles.form}>
      <Margins matches={form} />
      <dl>
        {figures.map(({ label, value }) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function LatestBadges({ badges }: { badges: Badge[] }) {
  const known = badges.filter(isKnown);
  const unlocked = known
    .filter((badge) => badge.unlocked)
    .sort((one, other) => (other.date ?? '').localeCompare(one.date ?? ''));

  return (
    <section className={`panel gilded crowned ${styles.badges}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('career.tab.badges')}</h2>
        <TabLink tab="badges">{t('career.badge.short', { count: unlocked.length, total: known.length })}</TabLink>
      </div>
      {unlocked.length === 0 ? (
        <p className="empty">{t('profile.noBadges')}</p>
      ) : (
        <ul>
          {unlocked.slice(0, 3).map(({ name }) => {
            const { title, description } = achievementText(name);
            return (
              <li key={name}>
                <img src={badgeImages[name]} alt="" width={52} height={52} />
                <span>
                  <b>{title}</b>
                  <small>{description}</small>
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

const mostPlayed = <Name,>(splits: Split<Name>[]) =>
  [...splits].sort((one, other) => other.played - one.played).slice(0, 4);

function Choices({ splits: { characters, arenas } }: { splits: PlayerStatistics['splits'] }) {
  if (!characters.length && !arenas.length) return <p className="empty">{t('career.noChoice')}</p>;
  return (
    <>
      <RateBars
        rates={mostPlayed(characters).map(({ name, win_rate, played }) => ({
          name: characterOf(name)?.name ?? name,
          image: characterOf(name)?.image,
          rate: win_rate,
          played,
        }))}
      />
      {arenas.length > 0 && <h3 className={styles.subtitle}>{t('career.byArena')}</h3>}
      <RateBars
        rates={mostPlayed(arenas).map(({ name, win_rate, played }) => ({
          name: arenaText(name).name,
          rate: win_rate,
          played,
        }))}
      />
    </>
  );
}
