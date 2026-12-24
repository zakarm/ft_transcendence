'use client';

import { ComponentProps, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import Dropdown from 'react-bootstrap/Dropdown';
import { RxDotsVertical } from 'react-icons/rx';
import { toast } from 'react-toastify';
import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import Loader from '@/components/Loader/Loader';
import ProfileView from '@/components/Career/ProfileView';
import { useGlobalContext } from '@/components/webSocket';
import api from '@/lib/api';
import { errorFor } from '@/lib/errors';
import usePageData from '@/lib/pageData';
import challenge from '@/lib/game/challenge';
import { profilePath } from '@/lib/stats';
import { t } from '@/lib/text';

/** What the player is to you. "unavailable" means that they blocked you. */
type Relation = 'self' | 'none' | 'sent' | 'received' | 'friend' | 'blocked' | 'unavailable';

type PlayerProfile = ComponentProps<typeof ProfileView>['profile'] & { relation: Relation; is_online: number };

export default function Player({ username }: { username: string }) {
  const router = useRouter();
  const { socket } = useGlobalContext();
  const { data: profile, status, failed, reload } = usePageData<PlayerProfile>(profilePath(username));

  // The player may answer a request or come online while you are looking
  useEffect(() => {
    socket?.addEventListener('message', reload);
    return () => socket?.removeEventListener('message', reload);
  }, [socket, reload]);

  const act = async (path: string, done: string) => {
    const { ok } = await api(path, 'POST', { username });
    if (ok) toast.success(done);
    else toast.error(t('problem.failed'));
    reload();
  };

  // The back end answers 400 for a player who doesn't exist
  if (status === 400 || status === 404)
    return (
      <ErrorScreen
        code="404"
        message={t('stats.noPlayer', { name: username })}
        link={{ href: '/rankings', label: t('error.players') }}
      />
    );
  if (status === 410)
    return (
      <ErrorScreen
        code="404"
        message={t('privacy.deletedPlayer')}
        link={{ href: '/rankings', label: t('error.players') }}
      />
    );
  if (failed) return <ErrorScreen code={errorFor(status)} />;
  if (!profile) return <Loader size="page" label={t('profile.loadingOther')} />;

  const { relation } = profile;
  const online = profile.is_online > 0;
  const block = () => act('friends-block', t('friends.done.isBlocked', { name: username }));
  const decline = (message: string) => () => act('friends-remove', message);

  return (
    <ProfileView
      profile={profile}
      actions={
        <>
          {relation === 'self' && (
            <Link href="/profile" className="button">
              {t('profile.own')}
            </Link>
          )}
          {relation === 'none' && (
            <button type="button" className="button" onClick={() => act('friends-add', t('friends.done.sent'))}>
              {t('friends.addFriend')}
            </button>
          )}
          {relation === 'sent' && (
            <>
              <button type="button" className="button" disabled>
                {t('friends.requestSent')}
              </button>
              <button type="button" className="button quiet" onClick={decline(t('friends.done.cancelled'))}>
                {t('friends.cancelRequest')}
              </button>
            </>
          )}
          {relation === 'received' && (
            <>
              <button
                type="button"
                className="button"
                onClick={() => act('friends-accept', t('friends.done.nowFriend', { name: username }))}
              >
                {t('friends.acceptRequest')}
              </button>
              <button type="button" className="button quiet" onClick={decline(t('friends.done.declined'))}>
                {t('friends.decline')}
              </button>
            </>
          )}
          {relation === 'friend' && (
            <>
              <button
                type="button"
                className="button"
                disabled={!online}
                onClick={() => challenge(profile.id, router.push)}
              >
                {online ? t('friends.challenge') : t('common.offline')}
              </button>
              <button
                type="button"
                className="button quiet"
                onClick={() => router.push(`/friends?username=${encodeURIComponent(username)}`)}
              >
                {t('friends.message')}
              </button>
              <Dropdown>
                <Dropdown.Toggle
                  as="button"
                  type="button"
                  bsPrefix="icon-button"
                  aria-label={t('friends.moreOptions', { name: username })}
                >
                  <RxDotsVertical />
                </Dropdown.Toggle>
                <Dropdown.Menu popperConfig={{ strategy: 'fixed' }}>
                  <Dropdown.Item onClick={decline(t('friends.done.noFriend', { name: username }))}>
                    {t('friends.removeFriend')}
                  </Dropdown.Item>
                  <Dropdown.Item onClick={block}>{t('friends.block')}</Dropdown.Item>
                </Dropdown.Menu>
              </Dropdown>
            </>
          )}
          {relation === 'blocked' && (
            <button
              type="button"
              className="button quiet"
              onClick={() => act('friends-unblock', t('friends.done.isUnblocked', { name: username }))}
            >
              {t('friends.unblock')}
            </button>
          )}
          {relation === 'unavailable' && <span>{t('friends.unavailable')}</span>}
        </>
      }
    />
  );
}
