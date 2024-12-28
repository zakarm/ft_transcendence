import LineChart from '@/components/LineChart/LineChart';
import statStyles from '@/components/stats/stats.module.css';
import { chartColors, lineOptions, lineStyle } from '@/lib/chartTheme';
import { LIVES } from '@/lib/four/table';
import { formatDuration, formatSpeed, type Goal, type MatchSeat } from '@/lib/stats';
import { t } from '@/lib/text';
import styles from './styles.module.css';

/** By place, from the winner on. */
const colors = [chartColors.win, '#ffc857', '#a98bff', chartColors.loss];
export const colorOfPlace = (place: number) => colors[place - 1] ?? chartColors.loss;

interface Props {
  /** From the winner to the first who was out. */
  players: MatchSeat[];
  goals: Goal[];
}

/** The lives of all four, from the first serve to the last goal. */
export function Lives({
  players,
  goals,
  gaveUp,
  seconds,
}: Props & { gaveUp: Record<number, number>; seconds: number }) {
  const options = lineOptions(true, {
    x: { type: 'linear', min: 0, ticks: { maxTicksLimit: 7, callback: (value) => formatDuration(Number(value)) } },
    y: { min: 0, suggestedMax: LIVES, ticks: { stepSize: 1, maxTicksLimit: LIVES + 1 } },
  });
  return (
    <div className={styles.chart}>
      <LineChart
        options={{
          ...options,
          interaction: { mode: 'nearest', axis: 'x', intersect: false },
          plugins: {
            ...options.plugins,
            tooltip: {
              ...options.plugins?.tooltip,
              callbacks: { title: ([item]) => t('stats.match.timelineTime', { time: formatDuration(item?.parsed.x) }) },
            },
          },
        }}
        data={{
          datasets: players.map((player, index) => ({
            ...lineStyle(colorOfPlace(index + 1)),
            label: player.name,
            tension: 0,
            stepped: 'before' as const,
            pointRadius: 0,
            data: [
              { x: 0, y: LIVES },
              ...goals.filter(({ seat }) => seat === player.seat).map((goal) => ({ x: goal.seconds, y: goal.lives })),
              ...(player.seat in gaveUp ? [{ x: gaveUp[player.seat], y: 0 }] : []),
              ...(player.is_winner ? [{ x: seconds, y: player.score }] : []),
            ],
          })),
        }}
      />
    </div>
  );
}

export function Goals({ players, goals }: Props) {
  const nameOf = (seat: number | null) => players.find((player) => player.seat === seat)?.name;
  return (
    <div className={statStyles.scroll}>
      <table className={statStyles.table}>
        <thead>
          <tr>
            <th scope="col">{t('four.record.time')}</th>
            <th scope="col">{t('four.record.lost')}</th>
            <th scope="col">{t('four.record.left')}</th>
            <th scope="col">{t('four.record.sentBy')}</th>
            <th scope="col" className={statStyles.wide}>
              {t('stats.match.hits')}
            </th>
            <th scope="col" className={statStyles.wide}>
              {t('stats.match.ballSpeed')}
            </th>
          </tr>
        </thead>
        <tbody>
          {goals.map((goal, index) => (
            <tr key={index}>
              <td>{formatDuration(goal.seconds)}</td>
              <td>
                <b>{nameOf(goal.seat)}</b>
              </td>
              <td>{goal.lives || t('four.record.out')}</td>
              <td>
                {goal.last_hit === goal.seat ? t('four.record.self') : nameOf(goal.last_hit) ?? t('four.record.serve')}
              </td>
              <td className={statStyles.wide}>{goal.hits}</td>
              <td className={statStyles.wide}>{formatSpeed(goal.top_speed)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
