'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { serverUnreachable } from '@/utils/notify';
import { accessIsAccepted, accessTimeLeft, renewAccess } from '@/lib/session';
import { clearPageData } from '@/lib/pageData';
import { rememberTimeZone } from '@/lib/timeZone';
import { SignedInContext } from '@/lib/signedIn';

/**
 * Keeps the session going. A token that has not ended opens the page at once, and the back end confirms it in
 * the background: it checks the token on every request anyway, so a false one never shows anybody's data.
 */
const AuthChecker = ({ children }: { children: React.ReactNode }) => {
  const router = useRouter();
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;

    const leave = () => {
      if (stopped) return;
      setSignedIn(false);
      router.push('/sign-in');
    };

    const renew = async () => {
      try {
        const renewed = await renewAccess();
        if (stopped) return;
        if (!renewed) return leave();
        setSignedIn(true);
        planRenewal();
      } catch (error) {
        if (stopped) return;
        serverUnreachable();
        // The session may still be good, so try again rather than sign the player out
        timer = setTimeout(renew, 10_000);
      }
    };

    const planRenewal = () => {
      clearTimeout(timer);
      // Never sooner than 30 seconds, in case the clock of this device is ahead
      timer = setTimeout(renew, Math.max(accessTimeLeft(), 30_000));
    };

    // Timers stop while a computer sleeps
    const onVisible = () => {
      if (document.visibilityState === 'visible' && accessTimeLeft() === 0) {
        clearTimeout(timer);
        renew();
      }
    };

    if (accessTimeLeft() > 0) {
      setSignedIn(true);
      planRenewal();
      accessIsAccepted()
        .then((accepted) => {
          if (!accepted && !stopped) return renew();
        })
        // The page says so itself when it can't load
        .catch(() => {});
    } else {
      renew();
    }
    document.addEventListener('visibilitychange', onVisible);
    rememberTimeZone();

    return () => {
      stopped = true;
      clearTimeout(timer);
      document.removeEventListener('visibilitychange', onVisible);
      clearPageData();
    };
  }, [router]);

  return <SignedInContext.Provider value={signedIn}>{children}</SignedInContext.Provider>;
};

export default AuthChecker;
