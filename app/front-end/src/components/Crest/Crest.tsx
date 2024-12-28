import Avatar from '@/components/Avatar/Avatar';
import styles from './Crest.module.css';

interface Props {
  src?: string | null;
  /** Shown on the plate under the portrait. */
  level?: number;
  gold?: boolean;
  className?: string;
}

/** A player's portrait, framed. Set "--size" in a class to change how wide it is. */
export default function Crest({ src, level, gold = true, className = '' }: Props) {
  return (
    <span className={`${styles.crest} ${gold ? styles.gold : ''} ${className}`}>
      <Avatar className="" src={src} />
      {level !== undefined && <span className={`honor ${styles.level}`}>{Math.floor(level)}</span>}
    </span>
  );
}
