'use client';

import type { ChartData, ChartOptions } from 'chart.js';
import dynamic from 'next/dynamic';
import { t } from '@/lib/text';

interface Props {
  options: ChartOptions<'line'>;
  data: ChartData<'line'>;
}

/** Its picture says nothing to a screen reader, which gets the same numbers as a table. */
export default function LineChart(props: Props) {
  const { labels = [] } = props.data;
  // A line without a name is only a mark to compare with
  const datasets = props.data.datasets.filter(({ label }) => label !== undefined);
  return (
    <>
      <Picture {...props} aria-hidden />
      {/* A table can’t be made small enough to hide by itself */}
      <div className="visually-hidden">
        <table>
          <thead>
            <tr>
              <th scope="col">{t('access.chart.when')}</th>
              {datasets.map(({ label }) => (
                <th key={label} scope="col">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map((name, row) => (
              <tr key={row}>
                <th scope="row">{String(name)}</th>
                {datasets.map(({ label, data }) => (
                  <td key={label}>{String(data[row] ?? '–')}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

/** The chart library arrives after the page, so the rest never waits for it. */
const Picture = dynamic<Props & { 'aria-hidden': true }>(() => import('./Chart'), {
  ssr: false,
});
