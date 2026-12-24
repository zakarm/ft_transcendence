import SafeImage from '../SafeImage/SafeImage';
import styles from './TournamentCard.module.css';
import { t } from '@/lib/text';

const SEATS = 8;

/** Tournaments without a cover of their own share these, so that a page of them doesn't look like one tournament. */
const covers = [
  '/assets/images/art/tournament.jpg',
  '/assets/images/art/online.jpg',
  '/assets/images/art/table-four.jpg',
  '/assets/images/art/local.jpg',
];

interface Props {
  id: number;
  name: string;
  /** Who made it, and when. */
  about: string;
  joined: number;
  image: string;
  state: 'open' | 'ongoing' | 'finished' | 'local';
  /** The buttons. */
  children: React.ReactNode;
}

const labelOf = (state: Props['state'], free: number) => {
  if (state !== 'open') return t(`tournaments.state.${state}`);
  return free <= 2 ? t('tournaments.seatsLeft', { count: free }) : t('tournaments.state.open');
};

export default function TournamentCard({ id, name, about, joined, image, state, children }: Props) {
  // Tournaments created without a cover used to get a banner from Steam
  const cover = image === covers[0] || image?.includes('steamstatic.com') ? '' : image;
  const free = SEATS - joined;

  return (
    <article className={`panel ${styles.card}`}>
      <div className={styles.image}>
        <SafeImage src={cover} fallback={covers[(id - 1 + covers.length) % covers.length]} />
      </div>
      <span className={`${styles.state} ${state === 'open' && free <= 2 ? styles.last : ''}`}>
        {labelOf(state, free)}
      </span>
      <h2 className={`truncate ${styles.name}`} title={name}>
        {name}
      </h2>
      <p className={styles.about}>{about}</p>
      <p className={styles.seats} aria-label={t('tournaments.players', { count: joined })}>
        {Array.from({ length: SEATS }, (_, index) => (
          <i key={index} className={index < joined ? styles.taken : ''} />
        ))}
        <span>{t('tournaments.seats', { count: joined })}</span>
      </p>
      <div className={styles.actions}>{children}</div>
    </article>
  );
}
