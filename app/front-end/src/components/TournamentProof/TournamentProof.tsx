import When from '@/components/When/When';
import type { ChainRecord, Proof, ResultMatch } from '@/lib/game/results';
import { t, type TextKey } from '@/lib/text';
import styles from './TournamentProof.module.css';

const chip = { verified: 'win', different: 'loss', waiting: '', unreachable: '' };

/** What the blockchain says about the scores of a finished tournament. */
export default function TournamentProof({ proof, matches }: { proof: Proof; matches: ResultMatch[] }) {
  if (proof.status === 'off') return null;
  const { status } = proof;
  const seats = matches.slice(0, 4).flatMap((match) => match.players);

  return (
    <section className="panel">
      <div className={`panel-head ${styles.head}`}>
        <h2 className="panel-title">{t('tournament.proof.title')}</h2>
        <span className={`result ${chip[status]} ${styles.status}`} role="status">
          {t(`tournament.proof.status.${status}`)}
        </span>
      </div>
      <p className={styles.note}>{t(`tournament.proof.note.${status}`)}</p>

      {'same_scores' in proof && proof.same_scores.includes(false) && (
        <>
          <h3 className={styles.subtitle}>{t('tournament.proof.changed')}</h3>
          <ul className={styles.changed}>
            {matches.map(
              ({ match_id, round, players: [one, two] }, index) =>
                !proof.same_scores[index] && (
                  <li key={match_id}>
                    {t('tournament.proof.match', {
                      round: t(`stats.round.${round}` as TextKey),
                      one: one.name,
                      two: two.name,
                    })}
                  </li>
                ),
            )}
          </ul>
        </>
      )}

      {'transaction' in proof && <Details record={proof} />}

      {'players' in proof && (
        <details className={styles.players}>
          <summary>{t('tournament.proof.players')}</summary>
          <p className={styles.note}>{t('tournament.proof.playersNote')}</p>
          <dl className={styles.hashes}>
            {proof.players.map(({ hash, is_same }, seat) => (
              <div key={seat}>
                <dt className="truncate">{seats[seat].name}</dt>
                <dd>
                  <code title={hash}>{shorten(hash)}</code>
                  {is_same === null && <span>{t('tournament.proof.forgotten')}</span>}
                  {is_same === false && <span className="result loss">{t('tournament.proof.changedPlayer')}</span>}
                </dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </section>
  );
}

const shorten = (hash: string) => `${hash.slice(0, 10)}…${hash.slice(-8)}`;

function Details({ record }: { record: ChainRecord }) {
  const code = (value: string, url: string | null) => {
    const text = <code>{value}</code>;
    return url ? (
      <a href={url} target="_blank" rel="noreferrer">
        {text}
      </a>
    ) : (
      text
    );
  };
  return (
    <dl className={styles.details}>
      <div>
        <dt>{t('tournament.proof.network')}</dt>
        <dd>{record.chain}</dd>
      </div>
      <div>
        <dt>{t('tournament.proof.block')}</dt>
        <dd>{record.block}</dd>
      </div>
      <div>
        <dt>{t('tournament.proof.recorded')}</dt>
        <dd>
          <When date={record.recorded_at} />
        </dd>
      </div>
      <div className={styles.long}>
        <dt>{t('tournament.proof.transaction')}</dt>
        <dd>{code(record.transaction, record.transaction_url)}</dd>
      </div>
      <div className={styles.long}>
        <dt>{t('tournament.proof.contract')}</dt>
        <dd>{code(record.contract, record.contract_url)}</dd>
      </div>
    </dl>
  );
}
