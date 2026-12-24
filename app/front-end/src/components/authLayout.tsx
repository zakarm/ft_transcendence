import Link from 'next/link';
import ArcadeScene from '@/components/ArcadeScene/ArcadeScene';
import LanguageSwitch from '@/components/LanguageSwitch/LanguageSwitch';
import Wordmark from '@/components/Wordmark/Wordmark';
import styles from './styles/authLayout.module.css';

interface Props {
  title: string;
  /** The last words of the title, in red. */
  titleEnd: string;
  /** Shown where 3D can't be drawn. */
  character: string;
  children: React.ReactNode;
}

/** The form, beside the arcade table. */
export default function AuthLayout({ title, titleEnd, character, children }: Props) {
  return (
    <main className={styles.layout}>
      <ArcadeScene character={character} slabClassName={styles.slab} tableClassName={styles.table} />
      <div className={styles.content}>
        <div className={styles.head}>
          <Link href="/" className={styles.brand}>
            <Wordmark hasLogo />
          </Link>
          <LanguageSwitch className="button quiet small" />
        </div>
        <h1 className={styles.title}>
          {title} <em>{titleEnd}</em>
        </h1>
        {children}
      </div>
    </main>
  );
}
