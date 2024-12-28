import { gameName } from '@/lib/brand';
import styles from './Wordmark.module.css';

interface Props {
  className?: string;
  hasLogo?: boolean;
  /** For the name beside the logo. */
  nameClassName?: string;
}

/** The name of the game. It takes the font size around it. */
export default function Wordmark({ className = '', hasLogo = false, nameClassName }: Props) {
  return (
    <span className={`${styles.wordmark} ${className}`}>
      {hasLogo && <img src="/assets/images/icons/LOGO.svg" alt={nameClassName ? gameName : ''} />}
      <span className={nameClassName}>{gameName}</span>
    </span>
  );
}
