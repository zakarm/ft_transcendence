'use client';

import AuthLayout from '@/components/authLayout';
import styles from '@/components/styles/authLayout.module.css';
import React, { useState } from 'react';
import { useRouter } from 'next/navigation';
import { FormEvent } from 'react';
import Cookies from 'js-cookie';
import { toast } from 'react-toastify';
import { serverUnreachable } from '@/utils/notify';
import Link from 'next/link';
import SocialAuth from '../../../components/socialAuth';
import showErrors from '@/utils/showErrors';
import { t } from '@/lib/text';

export default function SignUp() {
  const router = useRouter();
  const [isBusy, setIsBusy] = useState(false);

  const signUpPost = async (event: FormEvent<HTMLFormElement>) => {
    try {
      event.preventDefault();
      setIsBusy(true);
      const form = new FormData(event.currentTarget);
      const first_name = form.get('first_name') as string;
      const last_name = form.get('last_name') as string;
      const username = form.get('user_name') as string;
      const display_name = form.get('display_name') as string;
      const email = form.get('email') as string;
      const password = form.get('password') as string;
      const csrftoken = Cookies.get('csrftoken') || '';
      const response = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_HOST}/api/sign-up`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrftoken },
        body: JSON.stringify({
          first_name,
          last_name,
          username,
          display_name,
          email,
          password,
        }),
      });
      const data = await response.json();
      if (response.ok) {
        const { access, refresh } = data;
        toast.success(t('auth.created'));
        Cookies.set('access', access);
        Cookies.set('refresh', refresh);
        router.push('/game');
      } else {
        showErrors(data);
      }
    } catch (error: any) {
      serverUnreachable();
    } finally {
      setIsBusy(false);
    }
  };
  return (
    <AuthLayout title={t('auth.create')} titleEnd={t('auth.createEnd')} character="tamsin">
      <form className={styles.form} onSubmit={signUpPost}>
        <div className={styles.pair}>
          <label className="field">
            <span>{t('field.first_name')}</span>
            <input className="text-input" type="text" autoComplete="given-name" name="first_name" required />
          </label>
          <label className="field">
            <span>{t('field.last_name')}</span>
            <input className="text-input" type="text" autoComplete="family-name" name="last_name" required />
          </label>
          <label className="field">
            <span>{t('field.username')}</span>
            <input className="text-input" type="text" autoComplete="username" name="user_name" required />
          </label>
          <label className="field">
            <span>{t('field.display_name')}</span>
            <input className="text-input" type="text" autoComplete="nickname" name="display_name" required />
          </label>
        </div>
        <label className="field">
          <span>{t('field.email_name')}</span>
          <input className="text-input" type="email" autoComplete="email" name="email" required />
        </label>
        <label className="field">
          <span>{t('field.password')}</span>
          <input className="text-input" type="password" autoComplete="new-password" name="password" required />
        </label>
        <button className="button" type="submit" disabled={isBusy}>
          {isBusy ? t('auth.creating') : t('auth.createButton')}
        </button>
      </form>
      <p className={styles.divider}>{t('auth.orWith')}</p>
      <SocialAuth />
      <p className={styles.switch}>
        {t('auth.haveAccount')} <Link href="/sign-in">{t('auth.signIn')}</Link>
      </p>
    </AuthLayout>
  );
}
