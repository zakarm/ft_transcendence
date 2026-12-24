import styles from './stats.module.css';

export interface Figure {
  label: string;
  value: React.ReactNode;
  note?: React.ReactNode;
}

/** Numbers with their names. */
export default function Figures({ figures }: { figures: (Figure | false | null | undefined)[] }) {
  return (
    <dl className={styles.figures}>
      {figures.map(
        (figure) =>
          figure && (
            <div key={figure.label}>
              <dt>{figure.label}</dt>
              <dd>
                <span className={styles.value}>{figure.value}</span>
                {figure.note && <span className={styles.note}>{figure.note}</span>}
              </dd>
            </div>
          ),
      )}
    </dl>
  );
}
