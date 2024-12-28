import Link from 'next/link';
import ContrastToggle from '@/components/ContrastToggle';
import LanguageSwitch from '@/components/LanguageSwitch/LanguageSwitch';
import SoundToggle from '@/components/SoundToggle/SoundToggle';
import Wordmark from '@/components/Wordmark/Wordmark';
import { titled } from '@/lib/pageTitle';
import { getText } from '@/lib/serverText';
import GuestMatchLoader from './GuestMatchLoader';
import styles from './play.module.css';

export const generateMetadata = titled('access.title.play');

/** A match against the computer for visitors without an account. */
export default async function PlayPage() {
  const t = await getText();

  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <Link href="/" className={styles.brand}>
          <Wordmark />
        </Link>
        <p className={`by-key ${styles.keys}`}>
          <kbd>↑</kbd> <kbd>↓</kbd> {t('guest.move')} <kbd>{t('common.enter')}</kbd> {t('guest.attack')}{' '}
          <kbd>{t('common.space')}</kbd> {t('guest.pause')}
        </p>
        <div className={styles.tools}>
          <LanguageSwitch className="button quiet small" labelClassName={styles.language} />
          <ContrastToggle />
          <SoundToggle />
          <Link className="button quiet small" href="/sign-in">
            {t('error.signIn')}
          </Link>
        </div>
      </header>
      <main className={styles.main}>
        <GuestMatchLoader />
      </main>
    </div>
  );
}
