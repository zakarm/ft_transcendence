'use client';

import { isErrorCode, type ErrorCode } from '@/lib/errors';
import { t } from '@/lib/text';
import styles from './ErrorScreen.module.css';

interface Props {
  code?: ErrorCode;
  /** Replaces the usual explanation, when the page knows more. */
  message?: string;
  /** Replaces the way home. */
  link?: { href: string; label: string };
  /** Fills the window, for errors outside the signed-in pages. */
  fullscreen?: boolean;
  /** Offers to load the page again. It is off where that would only show the same error. */
  retry?: boolean;
}

/** Trying again can't help with these. */
const final: ErrorCode[] = ['400', '403', '404'];

/** Shown in place of a page that can't be shown. */
export default function ErrorScreen({ code = '500', message, link, fullscreen = false, retry = true }: Props) {
  const canRetry = retry && !final.includes(code);
  const way =
    link ??
    (code === '401' ? { href: '/sign-in', label: t('error.signIn') } : { href: '/game', label: t('error.home') });

  const screen = (
    <div className={`${styles.screen} ${fullscreen ? styles.fullscreen : ''}`} role="alert">
      {isErrorCode(code) && (
        <p className={styles.code} aria-hidden>
          {code}
        </p>
      )}
      <h1 className="page-title">{t(`error.${code}.title`)}</h1>
      <p className={styles.message}>{message ?? t(`error.${code}.message`)}</p>
      <div className={styles.actions}>
        {/* Full page loads, because the page and the data it holds can't be trusted any more */}
        {canRetry && (
          <button type="button" className="button" onClick={() => window.location.reload()}>
            {t('error.retry')}
          </button>
        )}
        <a className={`button ${canRetry ? 'quiet' : ''}`} href={way.href}>
          {way.label}
        </a>
      </div>
    </div>
  );
  // The signed-in pages already are inside of one
  return fullscreen ? <main>{screen}</main> : screen;
}
