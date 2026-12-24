import LineChart from '@/components/LineChart/LineChart';
import Loader from '@/components/Loader/Loader';
import { chartColors, lineOptions, lineStyle } from '@/lib/chartTheme';
import usePageData from '@/lib/pageData';
import type { PredictionsData } from '@/lib/StatisticsPageTypes/StatisticsPageTypes';
import { formatDay } from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './styles.module.css';

/** The scores that the back end expects in the next matches. It needs much longer for them than for all the rest. */
export default function Prediction() {
  const { data, failed } = usePageData<PredictionsData>('statistics/predictions');
  const scores = Array.isArray(data?.future_predictions) ? data.future_predictions : [];

  return (
    <section className={`panel ${styles.fill}`}>
      <div className="panel-head">
        <h2 className="panel-title">{t('prediction.title')}</h2>
      </div>
      {!data && !failed ? (
        <Loader label={t('prediction.loading')} />
      ) : scores.length > 0 ? (
        <div className={styles.chart}>
          <LineChart
            options={lineOptions(false, { x: { ticks: { maxTicksLimit: 4, maxRotation: 0 } } })}
            data={{
              labels: scores.map(({ date }) => formatDay(date, 'UTC', false)),
              datasets: [
                {
                  label: t('prediction.title'),
                  data: scores.map(({ predicted_score }) => predicted_score),
                  ...lineStyle(chartColors.win),
                },
              ],
            }}
          />
        </div>
      ) : (
        <p className="empty">{t('prediction.empty')}</p>
      )}
    </section>
  );
}
