import styles from './Meter.module.css';

interface Props {
  value: number;
  max: number;
  label: string;
}

/** A gold bar that fills up, for levels and goals. */
export default function Meter({ value, max, label }: Props) {
  return (
    <div
      className={styles.meter}
      role="progressbar"
      aria-label={label}
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={max}
    >
      <span style={{ width: `${max ? (value / max) * 100 : 0}%` }} />
    </div>
  );
}
