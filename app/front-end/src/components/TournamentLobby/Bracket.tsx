import React from 'react';
import styles from './Bracket.module.css';
import Avatar from '@/components/Avatar/Avatar';
import { t } from '@/lib/text';
import { TournamentData, TournamentData_User } from '@/lib/game/Tournament';

const Player = ({ user }: { user?: TournamentData_User }) => {
  const known = Boolean(user?.name);
  return (
    <div className={`${styles.player} ${known && !user?.status ? styles.out : ''}`}>
      <span className={styles.picture}>{user?.photoUrl && <Avatar className="" src={user.photoUrl} />}</span>
      <span className={`truncate ${styles.name}`} title={user?.name}>
        {user?.name || t('tournaments.undecided')}
      </span>
      <span className={styles.score}>{known ? user?.score : ''}</span>
      {known && !user?.status && <span className="visually-hidden">{t('access.bracket.out')}</span>}
    </div>
  );
};

const Match = ({ user1, user2 }: { user1?: TournamentData_User; user2?: TournamentData_User }) => (
  <div className={styles.match}>
    <Player user={user1} />
    <Player user={user2} />
  </div>
);

/** Quarterfinals on the outside, semifinals next to them, the final in the middle. */
const Bracket: React.FC<TournamentData> = ({ TournamentName, side1, side2 }: TournamentData) => {
  const round = (title: string, area: string, children: React.ReactNode) => (
    <section className={`${styles.round} ${styles[area]}`}>
      <h2>{title}</h2>
      <div className={styles.matches}>{children}</div>
    </section>
  );
  const matches = (list: TournamentData['side1']['quarterfinals']) =>
    list.map((match, index) => <Match key={index} user1={match?.user1} user2={match?.user2} />);

  return (
    <div className={styles.page}>
      <h1 className="page-title">{TournamentName || t('tournaments.one')}</h1>
      <div className={styles.bracket}>
        {round(t('tournaments.quarterFinals'), 'quarterLeft', matches(side1.quarterfinals))}
        {round(t('tournaments.semiFinal'), 'semiLeft', matches(side1.semifinals))}
        {round(
          t('tournaments.final'),
          'final',
          <Match user1={side1.finals[0]?.user1} user2={side2.finals[0]?.user1} />,
        )}
        {round(t('tournaments.semiFinal'), 'semiRight', matches(side2.semifinals))}
        {round(t('tournaments.quarterFinals'), 'quarterRight', matches(side2.quarterfinals))}
      </div>
    </div>
  );
};

export default Bracket;
