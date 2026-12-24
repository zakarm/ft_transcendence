import styles from './Radar.module.css';

interface Axis {
  name: string;
  /** From 0 to 1. The middle is what all players do on average. */
  value: number;
}

const center = { x: 200, y: 150 };
const radius = 112;

/** A point at a share of the way out, on one of the axes. The first axis goes up. */
function pointAt(index: number, count: number, share: number) {
  const angle = (2 * Math.PI * index) / count - Math.PI / 2;
  // Rounded, or the server and the browser may write another last digit
  const round = (value: number) => Math.round(value * 10) / 10;
  return [round(center.x + Math.cos(angle) * radius * share), round(center.y + Math.sin(angle) * radius * share)];
}

/** How a player compares, as a shape. The numbers belong beside it, because the picture says nothing aloud. */
export default function Radar({ axes }: { axes: Axis[] }) {
  const shape = (shareOf: (axis: Axis) => number) =>
    `M${axes.map((axis, index) => pointAt(index, axes.length, shareOf(axis)).join(' ')).join('L')}Z`;

  return (
    <svg className={styles.radar} viewBox="0 0 400 300" aria-hidden>
      {[1, 0.75, 0.5, 0.25].map((ring) => (
        <path key={ring} className={ring === 1 ? styles.edge : styles.ring} d={shape(() => ring)} />
      ))}
      {axes.map(({ name }, index) => {
        const [x, y] = pointAt(index, axes.length, 1);
        return <line key={name} className={styles.ring} x1={center.x} y1={center.y} x2={x} y2={y} />;
      })}
      <path className={styles.average} d={shape(() => 0.5)} />
      <path className={styles.shape} d={shape(({ value }) => value)} />
      {axes.map(({ name, value }, index) => {
        const [x, y] = pointAt(index, axes.length, value);
        const [labelX, labelY] = pointAt(index, axes.length, 1.1);
        const side = Math.sign(Math.round(labelX - center.x));
        return (
          <g key={name}>
            <path className={styles.mark} d={`M${x} ${y - 5}l5 5-5 5-5-5Z`} />
            {/* "direction" is the page's in the text, so a side needs the anchor for both */}
            <text x={labelX} y={labelY + 5} direction="ltr" textAnchor={side ? (side > 0 ? 'start' : 'end') : 'middle'}>
              {name}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
