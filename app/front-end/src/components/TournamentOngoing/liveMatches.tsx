import styles from '@/components/TournamentOngoing/styles.module.css';
import { UserInfoTypes, UserTypes } from '@/lib/tournament-ongoing-type/ongoingTypes';
import Avatar from '@/components/Avatar/Avatar';
import { t } from '@/lib/text';

function MatchPlayer({ user }: { user: UserInfoTypes }) {
  return (
    <span className={styles.player}>
      <Avatar className="" src={user.photoUrl} />
      <span className="truncate" title={user.name}>
        {user.name || t('tournaments.undecided')}
      </span>
    </span>
  );
}

function LiveTournamentMatches({ user1, user2 }: UserTypes) {
  if (user1.name === '')
    return (
      <div className={`panel ${styles.live}`}>
        <p className={styles.idle}>{t('tournaments.pick')}</p>
      </div>
    );

  return (
    <div className={`panel gilded ${styles.live}`}>
      <MatchPlayer user={user1} />
      <p className={styles.score}>
        {user1.score} <span>–</span> {user2.score}
      </p>
      <MatchPlayer user={user2} />
    </div>
  );
}

export { LiveTournamentMatches, MatchPlayer };
