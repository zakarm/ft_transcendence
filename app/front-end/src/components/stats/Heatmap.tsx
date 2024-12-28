import { currentLocale, t } from '@/lib/text';
import styles from './Heatmap.module.css';

// The first of January 2024 was a Monday
export const weekday = (index: number, length: 'short' | 'long' = 'short') =>
  new Date(Date.UTC(2024, 0, 1 + index)).toLocaleDateString(currentLocale(), { weekday: length, timeZone: 'UTC' });

const hours = [0, 3, 6, 9, 12, 15, 18, 21];

/** From 0, for nothing, to 4, for the busiest. */
const step = (count: number, most: number) => (count ? Math.ceil((4 * count) / most) : 0);

/** In words, when somebody plays most. */
export function busiestTime(week: number[][]) {
  const most = Math.max(...week.flat());
  if (!most) return null;
  const day = week.findIndex((counts) => counts.includes(most));
  const hour = t('unit.hour', { hour: hours[week[day].indexOf(most)] });
  return t('stats.page.busiest', { day: weekday(day, 'long'), hour });
}

/** Matches on each day of the week, in blocks of three hours. */
export default function Heatmap({ week }: { week: number[][] }) {
  const most = Math.max(...week.flat(), 4);
  return (
    <table className={styles.week}>
      <thead>
        <tr>
          <td />
          {hours.map((hour) => (
            <th key={hour} scope="col">
              {t('unit.hour', { hour })}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {week.map((counts, index) => (
          <tr key={index}>
            <th scope="row">{weekday(index)}</th>
            {counts.map((count, block) => (
              <td key={block} data-step={step(count, most)}>
                {count || ''}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
