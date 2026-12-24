'use client';
import { useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import Cookies from 'js-cookie';
import { Rally } from '@/components/Loader/Loader';
import MatchStage from '@/components/MatchScreens/MatchStage';
import PlayerCard from '@/components/PlayerCard/PlayerCard';
import useWebSocketTournament from '@/components/webSoket/WebSocketTournament';
import { t } from '@/lib/text';
import styles from '@/app/(app)/game/game.module.css';
import TournamentLobby from '../(tournamet-lobby)/TournamentLobby';

export default function TournamentPage() {
  const id = usePathname().split('/').pop();
  const [access] = useState(() => Cookies.get('access'));
  const { webSocket, filteredTournamentData, winner, ...match } = useWebSocketTournament(
    `${process.env.NEXT_PUBLIC_BACKEND_WS_HOST}/ws/pingpong/tournament/${id}/?token=${access}&watch=false`,
  );
  const { gameState, result } = match;

  if (!['TournamentLobby', 'winnerpage', 'lobby'].includes(gameState))
    return (
      <div className={styles.arena}>
        <MatchStage
          match={match}
          webSocket={webSocket}
          note={t('match.result.bracket')}
          actions={
            result?.recordId && (
              <Link href={`/match/${result.recordId}`} className="button quiet" target="_blank">
                {t('stats.match.summary')}
              </Link>
            )
          }
        />
      </div>
    );

  return (
    <div className={styles.arena}>
      <TournamentLobby {...filteredTournamentData} />
      {gameState === 'lobby' && (
        <div className={styles.overlay} role="status">
          <Rally />
          <p className={styles.overlayTitle}>{t('tournaments.finding')}</p>
          <p className={styles.note}>{t('tournaments.findingNote')}</p>
        </div>
      )}
      {gameState === 'winnerpage' && (
        <div className={styles.overlay}>
          <p className={`${styles.overlayTitle} ${styles.victory}`}>{t('tournaments.champion')}</p>
          <PlayerCard {...winner} />
          <Link href={`/game/Tournament/${id}/results`} className="button">
            {t('tournament.results')}
          </Link>
          <Link href="/tournaments" className="button quiet">
            {t('tournament.back')}
          </Link>
        </div>
      )}
    </div>
  );
}
