import styles from './Change.module.css';

/** A rating after a match, and how it got there. */
export default function Change({ before, after }: { before: number; after: number }) {
  const change = after - before;
  return (
    <>
      {after}{' '}
      <span className={change < 0 ? styles.down : styles.up}>{`${change < 0 ? '−' : '+'}${Math.abs(change)}`}</span>
    </>
  );
}
