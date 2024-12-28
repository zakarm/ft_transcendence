'use client';

import Crest from '@/components/Crest/Crest';
import Loader from '@/components/Loader/Loader';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import Statistics from '@/components/Statistics/Statistics';
import { type Career, careerPath, type Ladder } from '@/lib/career';
import { placeName } from '@/lib/names';
import usePageData from '@/lib/pageData';
import { rankName } from '@/lib/ranks';
import { t } from '@/lib/text';
import Badges from './Badges';
import CareerTabs, { useCareerTab } from './CareerTabs';
import Ladders from './Ladders';
import MatchList from './MatchList';
import Overview from './Overview';
import styles from './ProfileView.module.css';

export interface Profile {
  id: number;
  username: string;
  first_name: string | null;
  last_name: string | null;
  intro: string | null;
  quote: string | null;
  level: number | null;
  location: string | null;
  image_url: string | null;
  /** Only on another player's profile: your matches against them. */
  head_to_head?: { won: number; lost: number } | null;
}

interface Props {
  profile: Profile;
  actions: React.ReactNode;
  isMe?: boolean;
}

/** A player's career: their ranks, matches, statistics and badges. For "my profile" and the profiles of others. */
export default function ProfileView({ profile, actions, isMe = false }: Props) {
  const tab = useCareerTab();
  const player = isMe ? null : profile.username;
  const { data: career, failed } = usePageData<Career>(careerPath(player));
  const waiting = failed ? <p className="empty">{t('career.loadFailed')}</p> : <Loader />;

  return (
    <div className="page">
      {tab === 'overview' ? (
        <Header profile={profile} actions={actions} ranks={career?.ranks} />
      ) : (
        <SmallHeader profile={profile} ladder={career?.ranks.find(({ game }) => game === 'pong')} />
      )}

      <CareerTabs tab={tab} />

      {tab === 'overview' &&
        (career ? <Overview player={player} badges={career.badges} duels={profile.head_to_head} /> : waiting)}
      {tab === 'matches' && <MatchList player={player} />}
      {tab === 'statistics' && <Statistics player={player} />}
      {tab === 'badges' && (career ? <Badges badges={career.badges} /> : waiting)}
    </div>
  );
}

function Header({ profile, actions, ranks }: { profile: Profile; actions: React.ReactNode; ranks?: Ladder[] }) {
  const { username, first_name, last_name, location, quote, intro } = profile;
  const fullName = [first_name, last_name].filter(Boolean).join(' ');
  return (
    <section className={`panel gilded crowned ${styles.header}`}>
      <Crest className={styles.crest} src={profile.image_url} level={profile.level ?? 0} />
      <div className={styles.identity}>
        <h1 className={`page-title ${styles.name}`}>{username}</h1>
        <p>
          <bdi>{fullName}</bdi>
          {fullName && location ? ', ' : ''}
          <bdi>{location && placeName(location)}</bdi>
        </p>
        {quote && (
          <p className={styles.quiet} dir="auto">
            {quote}
          </p>
        )}
        {intro && (
          <p className={styles.quiet} dir="auto">
            {intro}
          </p>
        )}
        <div className={styles.actions}>{actions}</div>
      </div>
      {ranks && <Ladders ranks={ranks} />}
    </section>
  );
}

/** On the other tabs, so that what they are about starts higher up. */
function SmallHeader({ profile, ladder }: { profile: Profile; ladder?: Ladder }) {
  const { username, image_url, level, location } = profile;
  const place = location && placeName(location);
  return (
    <section className={`panel gilded crowned ${styles.header} ${styles.small}`}>
      <Crest className={styles.crest} src={image_url} />
      <div className={styles.identity}>
        <h1 className={`page-title ${styles.name}`}>{username}</h1>
        <p>
          {t('career.level', { level: Math.floor(level ?? 0) })}
          {place && ', '}
          <bdi>{place}</bdi>
        </p>
      </div>
      {ladder && (
        <div className={styles.rank}>
          <RankEmblem rank={ladder.crest} className={styles.emblem} />
          <span>
            <strong className={ladder.crest ? 'honor' : undefined}>{rankName(ladder.crest)}</strong>
            <span>
              {ladder.position
                ? t('career.place', { game: t('rank.pong'), place: ladder.position })
                : t('career.unplaced', { game: t('rank.pong') })}
            </span>
          </span>
        </div>
      )}
    </section>
  );
}
