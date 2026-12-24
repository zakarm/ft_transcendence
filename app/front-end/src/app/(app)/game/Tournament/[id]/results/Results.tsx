'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import Loader from '@/components/Loader/Loader';
import Bracket from '@/components/TournamentLobby/Bracket';
import TournamentProof from '@/components/TournamentProof/TournamentProof';
import { errorFor } from '@/lib/errors';
import { resultsPath, toBracket, type TournamentResults } from '@/lib/game/results';
import usePageData from '@/lib/pageData';
import { t } from '@/lib/text';
import styles from './styles.module.css';

/** How long to wait before asking again whether the scores are on the blockchain. */
const askAgain = 6_000;

export default function Results({ id }: { id: string }) {
  const { data: results, status, failed, reload } = usePageData<TournamentResults>(resultsPath(id));

  useEffect(() => {
    if (results?.proof.status !== 'waiting') return;
    const timer = setTimeout(reload, askAgain);
    return () => clearTimeout(timer);
  }, [results, reload]);

  if (failed)
    return <ErrorScreen code={errorFor(status)} message={status === 404 ? t('tournament.notFound') : undefined} />;
  if (!results) return <Loader size="page" label={t('tournament.loading')} />;

  const { tournament_name: name, matches, proof } = results;
  return (
    <div className={styles.page}>
      {matches ? (
        <div className={styles.bracket}>
          <Bracket {...toBracket(name, matches)} />
        </div>
      ) : (
        <div className="page">
          <h1 className="page-title">{name}</h1>
          <p className="empty">{t('tournament.incomplete')}</p>
        </div>
      )}
      <div className={styles.below}>
        {matches && <TournamentProof proof={proof} matches={matches} />}
        <Link href="/tournaments" className={`button quiet ${styles.back}`}>
          {t('tournament.back')}
        </Link>
      </div>
    </div>
  );
}
