'use client';

import { useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { FaUserPlus } from 'react-icons/fa6';
import { toast } from 'react-toastify';
import Loader from '@/components/Loader/Loader';
import { useRefreshFrame } from '@/components/mainContainer';
import NavBar from '@/components/NavBar/NavBar';
import { useGlobalContext } from '@/components/webSocket';
import api from '@/lib/api';
import type { FriendsAnswer } from '@/lib/friends';
import usePageData from '@/lib/pageData';
import { t } from '@/lib/text';
import AddFriend from './AddFriend';
import Chats from './Chats';
import { Blocked, Requests } from './People';
import styles from './Friends.module.css';

const tabs = ['chats', 'requests', 'blocked'] as const;

/** Changes something between you and another player, and says how it went. */
export type Act = (path: string, username: string, done: string) => Promise<void>;

/** The open tab, the open chat and the search are in the address, so that a link can lead to them. */
export default function Friends() {
  const router = useRouter();
  const address = useSearchParams();
  const { socket } = useGlobalContext();
  const refreshFrame = useRefreshFrame();
  const { data, failed, reload } = usePageData<FriendsAnswer>('friends');
  const blocked = usePageData<FriendsAnswer>('blocked-friends');
  const reloadBlocked = blocked.reload;
  const wanted = address.get('tab');
  const tab = tabs.find((id) => id === wanted) ?? 'chats';
  const chat = address.get('username');

  // Friends come online, and requests arrive and are answered, while the page is open
  useEffect(() => {
    socket?.addEventListener('message', reload);
    return () => socket?.removeEventListener('message', reload);
  }, [socket, reload]);

  const act: Act = async (path, username, done) => {
    const { ok } = await api(path, 'POST', { username });
    if (ok) toast.success(done);
    else toast.error(t('problem.failed'));
    await Promise.all([reload(), reloadBlocked()]);
    refreshFrame();
  };

  const friends = data?.friends.filter((friend) => friend.is_accepted) ?? [];
  const requests = data?.friends.filter((friend) => !friend.is_accepted) ?? [];
  const received = requests.filter((request) => !request.is_user_from).length;

  return (
    <div className={`page ${styles.page} ${tab === 'chats' ? styles.fixed : ''} ${chat ? styles.open : ''}`}>
      <div className={`page-head ${styles.head}`}>
        <h1 className="page-title in-bar">{t('friends.title')}</h1>
        <button type="button" className="button" onClick={() => router.push('/friends?tab=find')}>
          <FaUserPlus aria-hidden />
          {t('friends.addFriend')}
        </button>
      </div>
      <div className={styles.tabs}>
        <NavBar
          tabs={tabs}
          label={(name) => t(`friends.tab.${name}`)}
          counts={{ requests: received }}
          open={tab}
          onChange={(name) => router.replace(name === 'chats' ? '/friends' : `/friends?tab=${name}`)}
        />
      </div>
      {failed ? (
        <p className="empty">{t('friends.loadFailed')}</p>
      ) : !data ? (
        <Loader label={t('chat.loadingFriends')} />
      ) : (
        <>
          {tab === 'chats' && <Chats friends={friends} me={data.username} chosen={chat} act={act} />}
          {tab === 'requests' && <Requests requests={requests} act={act} />}
          {tab === 'blocked' && (
            <Blocked people={blocked.data?.friends.filter((friend) => friend.blocked) ?? null} act={act} />
          )}
          <AddFriend
            isOpen={wanted === 'find'}
            known={data.friends}
            act={act}
            onClose={() => router.replace('/friends')}
          />
        </>
      )}
    </div>
  );
}
