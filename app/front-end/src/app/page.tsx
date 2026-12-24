import Link from 'next/link';
import ArcadeScene from '@/components/ArcadeScene/ArcadeScene';
import ContrastToggle from '@/components/ContrastToggle';
import LanguageSwitch from '@/components/LanguageSwitch/LanguageSwitch';
import SoundToggle from '@/components/SoundToggle/SoundToggle';
import WakeServer from '@/components/WakeServer';
import Wordmark from '@/components/Wordmark/Wordmark';
import { getText } from '@/lib/serverText';
import styles from './styles/LandingPage.module.css';

const LandingPage = async () => {
  const t = await getText();
  return (
    <div className={styles.page}>
      <WakeServer />
      <ArcadeScene character="lumen" slabClassName={styles.slab} tableClassName={styles.scene} />
      <header className={styles.header}>
        <Wordmark hasLogo nameClassName={styles.name} />
        <div className={styles.tools}>
          <LanguageSwitch className="button quiet small" labelClassName={styles.language} />
          <ContrastToggle />
          <SoundToggle />
          <Link className="button quiet small" href="/sign-in">
            {t('landing.signIn')}
          </Link>
        </div>
      </header>
      <main className={styles.hero}>
        <div className={styles.copy}>
          <h1 className={styles.headline}>
            {t('landing.headline')}
            <br />
            <em>{t('landing.seven')}</em> {t('landing.headlineEnd')}
          </h1>
          <p className={styles.lead}>{t('landing.lead')}</p>
          <div className={styles.actions}>
            <Link className="button hero" href="/play">
              {t('guest.play')}
            </Link>
            <Link className={`button quiet ${styles.cta}`} href="/sign-up">
              {t('guest.createAccount')}
            </Link>
          </div>
          <p className={styles.free}>{t('guest.free')}</p>
        </div>
      </main>
      <footer className={styles.footer}>
        <span>© 2024 ft_transcendence</span>
        <a href="https://github.com/zakarm/ft_transcendence" target="_blank" rel="noopener noreferrer">
          {t('landing.madeBy')}
        </a>
      </footer>
    </div>
  );
};

export default LandingPage;
