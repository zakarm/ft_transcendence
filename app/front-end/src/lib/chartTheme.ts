import type { ChartOptions } from 'chart.js';
import { contrastIsHigh, motionIsReduced } from './preferences';

/** Colors checked for contrast and color-blind separation on the panel surface. */
const standard = { win: '#27b299', loss: '#ff4755', text: '#a9a8bd', grid: '#2f3449', surface: '#161625' };
const strong = { win: '#57f0d3', loss: '#ff9aa1', text: '#ffffff', grid: '#8c8c8c', surface: '#000000' };
const current = () => (contrastIsHigh() ? strong : standard);

export const chartColors = {
  get win() {
    return current().win;
  },
  get loss() {
    return current().loss;
  },
  get text() {
    return current().text;
  },
  get grid() {
    return current().grid;
  },
  get surface() {
    return current().surface;
  },
};

export const chartFont = { family: 'Tektur, Changa, system-ui, sans-serif', size: 12 };

const tooltip = {
  backgroundColor: '#2c3143',
  titleColor: '#ffebeb',
  bodyColor: '#ffebeb',
  padding: 10,
  cornerRadius: 0,
  boxPadding: 4,
  titleFont: chartFont,
  bodyFont: chartFont,
  // A line without a name is a mark to compare with, not a value
  filter: ({ dataset }: { dataset: { label?: string } }) => dataset.label !== undefined,
};

interface Axis {
  type?: 'linear' | 'category';
  min?: number;
  max?: number;
  suggestedMax?: number;
  reverse?: boolean;
  ticks?: {
    maxTicksLimit?: number;
    maxRotation?: number;
    precision?: number;
    stepSize?: number;
    callback?: (value: number | string) => string;
  };
}

/** Shared look for the line charts: quiet axes, hover anywhere on the plot. */
export function lineOptions(legend = false, axes: { x?: Axis; y?: Axis } = {}): ChartOptions<'line'> {
  const ticks = { color: chartColors.text, font: chartFont };
  return {
    responsive: true,
    maintainAspectRatio: false,
    ...(motionIsReduced() && { animation: false }),
    interaction: { mode: 'index', intersect: false },
    plugins: {
      legend: {
        display: legend,
        align: 'end',
        labels: { color: chartColors.text, font: chartFont, usePointStyle: true, boxHeight: 7 },
      },
      title: { display: false },
      tooltip,
    },
    scales: {
      x: {
        ...axes.x,
        grid: { display: false },
        border: { color: chartColors.grid },
        ticks: { ...ticks, ...axes.x?.ticks },
      } as object,
      y: {
        ...axes.y,
        grid: { color: chartColors.grid },
        border: { display: false },
        ticks: { ...ticks, maxTicksLimit: 5, ...axes.y?.ticks },
      } as object,
    },
  };
}

/** The look of a line. When it is filled, the surface under it is tinted. */
export function lineStyle(color: string, filled = false) {
  return {
    borderColor: color,
    backgroundColor: color,
    borderWidth: 2,
    pointRadius: 4,
    pointHoverRadius: 6,
    pointBorderColor: chartColors.surface,
    pointBorderWidth: 2,
    tension: 0.25,
    ...(filled && { fill: { target: 'start', above: `${color}22`, below: `${color}22` } }),
  };
}

/** A dashed line at one height, to compare with. */
export const averageLine = (value: number, length: number) => ({
  data: Array<number>(length).fill(value),
  borderColor: chartColors.text,
  borderWidth: 1.5,
  borderDash: [6, 4],
  pointRadius: 0,
  pointHoverRadius: 0,
});
