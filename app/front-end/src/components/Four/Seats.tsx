import Crest from '@/components/Crest/Crest';
import { SEATS } from '@/lib/four/table';
import type { FourPlayer } from '@/lib/four/useFour';
import { t } from '@/lib/text';
import styles from './Seats.module.css';

interface Props {
  players: FourPlayer[];
  votes: number[];
  userId: number | null;
}

/** The four places of a match that has not started yet. */
export default function Seats({ players, votes, userId }: Props) {
  return (
    <ol className={styles.seats}>
      {SEATS.map((seat, index) => {
        const player = players[index];
        if (!player)
          return (
            <li key={seat} className={styles.empty}>
              <i aria-hidden />
              <span>{t('four.queue.empty')}</span>
            </li>
          );
        const isReady = player.user_id !== null && votes.includes(player.user_id);
        return (
          <li key={seat} className={isReady ? styles.ready : undefined}>
            <Crest src={player.image_url} gold={player.user_id === userId} className={styles.crest} />
            <strong className="truncate">{player.name}</strong>
          </li>
        );
      })}
    </ol>
  );
}
