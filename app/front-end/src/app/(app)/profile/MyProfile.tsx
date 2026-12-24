'use client';

import Link from 'next/link';
import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import Loader from '@/components/Loader/Loader';
import ProfileView, { type Profile } from '@/components/Career/ProfileView';
import { errorFor } from '@/lib/errors';
import usePageData from '@/lib/pageData';
import { t } from '@/lib/text';

export default function MyProfile() {
  const { data: profile, status, failed } = usePageData<Profile>('profile');

  if (failed) return <ErrorScreen code={errorFor(status)} />;
  if (!profile) return <Loader size="page" label={t('profile.loading')} />;
  return (
    <ProfileView
      isMe
      profile={profile}
      actions={
        <>
          <Link href="/game" className="button">
            {t('profile.play')}
          </Link>
          <Link href="/settings" className="button quiet">
            {t('profile.edit')}
          </Link>
        </>
      }
    />
  );
}
