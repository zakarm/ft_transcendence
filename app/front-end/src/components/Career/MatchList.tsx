import { useEffect, useState } from 'react';
import { toast } from 'react-toastify';
import Loader from '@/components/Loader/Loader';
import Figures from '@/components/stats/Figures';
import api from '@/lib/api';
import { CareerMatch, CareerMatches, careerPath, games, matchModes, results } from '@/lib/career';
import usePageData from '@/lib/pageData';
import { formatDuration, formatNumber, formatShare } from '@/lib/stats';
import { t, TextKey } from '@/lib/text';
import ExportMenu from './ExportMenu';
import MatchTable from './MatchTable';
import styles from './MatchList.module.css';

const filters = [
  { name: 'mode', options: matchModes },
  { name: 'result', options: results },
] as const;

type Filters = Record<'game' | (typeof filters)[number]['name'], string>;

/** Every match of a player, in every game. Without a name, those of the player who is signed in. */
export default function MatchList({ player }: { player: string | null }) {
  const [chosen, setChosen] = useState<Filters>({ game: '', mode: '', result: '' });
  const query = new URLSearchParams(Object.entries(chosen).filter(([, value]) => value)).toString();
  const path = careerPath(player, `/matches${query && `?${query}`}`);
  const { data, failed } = usePageData<CareerMatches>(path);

  return (
    <>
      <div className={styles.head}>
        <div className="segments" role="group" aria-label={t('career.game.label')}>
          {['', ...games].map((game) => (
            <button
              key={game}
              type="button"
              aria-pressed={chosen.game === game}
              onClick={() => setChosen({ ...chosen, game })}
            >
              {t(`career.game.${game || 'all'}` as TextKey)}
            </button>
          ))}
        </div>
        <div className={styles.filters}>
          {filters.map(({ name, options }) => (
            <select
              key={name}
              className="text-input"
              aria-label={t(`career.${name}.label`)}
              value={chosen[name]}
              onChange={(event) => setChosen({ ...chosen, [name]: event.target.value })}
            >
              <option value="">{t(`career.${name}.all`)}</option>
              {options.map((option) => (
                <option key={option} value={option}>
                  {t(`career.${name}.${option}` as TextKey)}
                </option>
              ))}
            </select>
          ))}
          {player === null && <ExportMenu />}
        </div>
      </div>
      {failed ? (
        <p className="empty">{t('career.loadFailed')}</p>
      ) : !data ? (
        <Loader />
      ) : data.matches.length === 0 ? (
        <p className="empty">{t(query ? 'career.emptyFilter' : 'career.empty')}</p>
      ) : (
        <>
          {data.totals && (
            <div className={styles.totals}>
              <Figures
                figures={[
                  { label: t('career.totals.played'), value: formatNumber(data.totals.played) },
                  { label: t('career.totals.wins'), value: formatNumber(data.totals.wins) },
                  {
                    label: t('career.totals.rate'),
                    value: formatShare(Math.round((data.totals.wins / data.totals.played) * 100)),
                  },
                  { label: t('career.totals.time'), value: formatDuration(data.totals.seconds) },
                ]}
              />
            </div>
          )}
          <Rows key={path} path={path} first={data} />
        </>
      )}
    </>
  );
}

function Rows({ path, first }: { path: string; first: CareerMatches }) {
  const [older, setOlder] = useState<CareerMatch[]>([]);
  const [next, setNext] = useState(first.next);
  const [isLoading, setIsLoading] = useState(false);

  // A newer answer starts the list over, or a match could be missing between the two parts
  useEffect(() => {
    setOlder([]);
    setNext(first.next);
  }, [first]);

  const showOlder = async () => {
    setIsLoading(true);
    const { ok, data } = await api<CareerMatches>(`${path}${path.includes('?') ? '&' : '?'}before=${next}`);
    setIsLoading(false);
    if (!ok || !data) return void toast.error(t('career.loadFailed'));
    setOlder((known) => [...known, ...data.matches]);
    setNext(data.next);
  };

  return (
    <section className="panel" aria-label={t('career.tab.matches')}>
      <MatchTable matches={[...first.matches, ...older]} />
      {next !== null && (
        <button type="button" className={`button quiet ${styles.older}`} disabled={isLoading} onClick={showOlder}>
          {t('career.older')}
        </button>
      )}
    </section>
  );
}
