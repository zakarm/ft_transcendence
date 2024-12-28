import styles from './Columns.module.css';

export interface Column {
  /** Tells the columns apart. */
  id: string | number;
  value: number;
  /** Under the column. Not every one needs one. */
  label?: string;
  /** On top of the column. */
  text?: string;
  /** In red. */
  isLost?: boolean;
  /** All of it in words, for screen readers and as a tip. */
  description: string;
}

/** Amounts side by side. */
export default function Columns({ label, columns }: { label: string; columns: Column[] }) {
  const most = Math.max(...columns.map(({ value }) => value), 0) || 1;
  return (
    <ol className={styles.columns} aria-label={label}>
      {columns.map(({ id, value, label: name, text, isLost, description }) => (
        <li
          key={id}
          className={isLost ? styles.lost : undefined}
          title={description}
          style={{ '--part': value / most } as React.CSSProperties}
        >
          <span className="visually-hidden">{description}</span>
          <span className={styles.plot} aria-hidden>
            {text && <b>{text}</b>}
            {value > 0 && <i />}
          </span>
          <span className={styles.name} aria-hidden>
            {name}
          </span>
        </li>
      ))}
    </ol>
  );
}
