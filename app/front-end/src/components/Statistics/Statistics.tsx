'use client';

import { useEffect, useRef, useState } from 'react';
import Loader from '@/components/Loader/Loader';
import usePageData from '@/lib/pageData';
import { statisticsPath, type PlayerStatistics } from '@/lib/stats';
import { useTimeZone } from '@/lib/timeZone';
import { t } from '@/lib/text';
import Opponents from './Opponents';
import PlayStyle from './PlayStyle';
import Results from './Results';
import styles from './styles.module.css';

const views = ['results', 'style', 'opponents'] as const;
const modes = ['ranked', 'online', 'tournament', 'computer'] as const;
const periods = ['all', '90', '30', '7'] as const;

/** How somebody plays Pong. Without a name, the player who is signed in. */
export default function Statistics({ player }: { player: string | null }) {
  const [view, setView] = useState<(typeof views)[number]>('results');
  const [mode, setMode] = useState<string>('ranked');
  const [period, setPeriod] = useState<string>('all');
  const { data, failed } = usePageData<PlayerStatistics>(statisticsPath(useTimeZone(), player, mode, period));
  const mine = player === null;

  // While other matches load, the ones before stay on the page
  const last = useRef<PlayerStatistics | null>(null);
  useEffect(() => {
    if (data) last.current = data;
  }, [data]);
  const shown = data ?? last.current;

  if (failed) return <p className="empty">{t('stats.loadFailed')}</p>;
  if (!shown) return <Loader label={t('stats.page.loading')} />;

  return (
    <>
      <div className={styles.head}>
        <div className="segments" role="group" aria-label={t('stats.page.view')}>
          {views.map((id) => (
            <button key={id} type="button" aria-pressed={id === view} onClick={() => setView(id)}>
              {t(`stats.page.${id}`)}
            </button>
          ))}
        </div>
        <div className={styles.filters}>
          <select
            className="text-input"
            aria-label={t('stats.page.mode')}
            value={mode}
            onChange={(event) => setMode(event.target.value)}
          >
            {modes.map((value) => (
              <option key={value} value={value}>
                {t(`stats.mode.${value}`)}
              </option>
            ))}
          </select>
          <select
            className="text-input"
            aria-label={t('stats.page.period')}
            value={period}
            onChange={(event) => setPeriod(event.target.value)}
          >
            {periods.map((value) => (
              <option key={value} value={value}>
                {t(`stats.period.${value}`)}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className={data ? undefined : styles.stale} aria-busy={!data}>
        {shown.results.played === 0 ? (
          <section className="panel">
            <p className="empty">{t('stats.page.empty')}</p>
          </section>
        ) : (
          <>
            {view === 'results' && <Results data={shown} mine={mine} predict={mine && mode === 'ranked'} />}
            {view === 'style' && <PlayStyle data={shown} mine={mine} />}
            {view === 'opponents' && <Opponents data={shown} />}
          </>
        )}
      </div>
    </>
  );
}
