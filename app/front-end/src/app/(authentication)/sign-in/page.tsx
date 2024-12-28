'use client';
import AuthLayout from '@/components/authLayout';
import styles from '@/components/styles/authLayout.module.css';
import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { FormEvent } from 'react';
import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import { serverUnreachable } from '@/utils/notify';
import Link from 'next/link';
import SocialAuth from '../../../components/socialAuth';
import TwoFa from '../../../components/twoFa';
import showErrors from '@/utils/showErrors';
import { t } from '@/lib/text';

export default function SignInPage() {
  const router = useRouter();
  const [twoFaToken, setTwoFaToken] = useState<string>('');

  /* A social sign-in comes back here when the account also needs a 2FA code */
  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('two_fa_token');
    if (token) setTwoFaToken(token);
  }, []);

  const [isBusy, setIsBusy] = useState(false);

  const signInPost = async (event: FormEvent<HTMLFormElement>) => {
    try {
      event.preventDefault();
      setIsBusy(true);
      const form = new FormData(event.currentTarget);
      const email = form.get('email') as string;
      const password = form.get('password') as string;
      const csrftoken = Cookies.get('csrftoken') || '';
      const response = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/sign-in`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrftoken,
        },
        body: JSON.stringify({ email, password }),
      });
      const data = await response.json();
      if (response.ok) {
        const { access, refresh, is_2fa_enabled, two_fa_token } = data;
        if (is_2fa_enabled == 'True') {
          setTwoFaToken(two_fa_token);
        } else {
          toast.success(t('auth.welcomeDone'));
          Cookies.set('access', access, { path: '/' });
          Cookies.set('refresh', refresh, { path: '/' });
          router.push('/game');
        }
      } else {
        showErrors(data);
      }
    } catch (error) {
      serverUnreachable();
    } finally {
      setIsBusy(false);
    }
  };
  return (
    <AuthLayout title={t('auth.welcome')} titleEnd={t('auth.welcomeEnd')} character="vireo">
      {twoFaToken && <TwoFa token={twoFaToken} qr={false} />}
      <form className={styles.form} onSubmit={signInPost}>
        <label className="field">
          <span>{t('field.email_name')}</span>
          <input className="text-input" type="email" autoComplete="email" name="email" required />
        </label>
        <label className="field">
          <span>{t('field.password')}</span>
          <input className="text-input" type="password" autoComplete="current-password" name="password" required />
        </label>
        <button className="button" type="submit" disabled={isBusy}>
          {isBusy ? t('auth.signingIn') : t('auth.signIn')}
        </button>
      </form>
      <p className={styles.divider}>{t('auth.orWith')}</p>
      <SocialAuth />
      <p className={styles.switch}>
        {t('auth.newHere')} <Link href="/sign-up">{t('auth.createLink')}</Link>
      </p>
    </AuthLayout>
  );
}
