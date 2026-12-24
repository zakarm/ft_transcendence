import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import { useRefreshFrame } from '@/components/mainContainer';
import { useGlobalContext } from '@/components/webSocket';
import api from '@/lib/api';
import type { Friendship, Message, Notifications } from '@/lib/friends';
import usePageData from '@/lib/pageData';
import { currentLocale, t } from '@/lib/text';
import Conversation from './Conversation';
import type { Act } from './Friends';
import useMessages from './useMessages';
import styles from './Friends.module.css';

interface Props {
  friends: Friendship[];
  /** Your own name. */
  me: string;
  /** Whose chat the address asks for. */
  chosen: string | null;
  act: Act;
}

function shortTime(timestamp: string) {
  const date = new Date(timestamp);
  const now = new Date();
  const yesterday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
  if (date.toDateString() === now.toDateString())
    return date.toLocaleTimeString(currentLocale(), { hour: 'numeric', minute: '2-digit' });
  if (date.toDateString() === yesterday.toDateString()) return t('common.yesterday');
  return date.toLocaleDateString(currentLocale(), { month: 'short', day: 'numeric' });
}

/** The notifications about messages that were not read yet, by who sent them. */
function useUnread() {
  const { socket } = useGlobalContext();
  const refreshFrame = useRefreshFrame();
  const { data, reload } = usePageData<Notifications>('notifications');

  useEffect(() => {
    socket?.addEventListener('message', reload);
    return () => socket?.removeEventListener('message', reload);
  }, [socket, reload]);

  const from = useCallback(
    (username: string) =>
      (data?.notifications ?? []).filter(({ is_chat_notif, action_by }) => is_chat_notif && action_by === username),
    [data],
  );
  const markRead = useCallback(
    async (username: string) => {
      const read = from(username);
      if (!read.length) return;
      await Promise.all(read.map(({ notification_id }) => api(`notification-delete/${notification_id}`, 'DELETE')));
      await reload();
      refreshFrame();
    },
    [from, reload, refreshFrame],
  );
  return { from, markRead };
}

export default function Chats({ friends, me, chosen, act }: Props) {
  const { messages, send } = useMessages();
  const { from: unreadFrom, markRead } = useUnread();
  const [search, setSearch] = useState('');
  // Where there is room for both, the latest chat is open from the start
  const [hasRoom, setHasRoom] = useState(false);
  useEffect(() => {
    const query = window.matchMedia('(min-width: 768px)');
    const update = () => setHasRoom(query.matches);
    update();
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);

  const chats = useMemo(() => {
    const last = new Map<string, Message>();
    for (const message of messages) last.set(message.sender === me ? message.receiver : message.sender, message);
    return friends
      .map((friend) => ({ ...friend, last: last.get(friend.user.username) }))
      .sort(
        (one, other) =>
          (Date.parse(other.last?.timestamp ?? '') || 0) - (Date.parse(one.last?.timestamp ?? '') || 0) ||
          other.user.is_online - one.user.is_online,
      );
  }, [friends, messages, me]);

  const open = chosen
    ? friends.find(({ user }) => user.username.toLowerCase() === chosen.toLowerCase())
    : hasRoom
      ? chats[0]
      : undefined;
  const openName = open?.user.username;

  useEffect(() => {
    if (openName) markRead(openName);
  }, [openName, markRead]);

  if (friends.length === 0) return <p className="empty">{t('friends.none')}</p>;
  const shown = chats.filter(({ user }) => user.username.toLowerCase().includes(search.trim().toLowerCase()));

  return (
    <div className={styles.chats}>
      <div className={styles.side}>
        <input
          className="text-input"
          type="search"
          aria-label={t('chat.search')}
          placeholder={t('chat.search')}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <ul className={styles.list}>
          {shown.map(({ user, last }) => {
            const unread = unreadFrom(user.username).length;
            return (
              <li key={user.id}>
                <Link
                  href={`/friends?username=${encodeURIComponent(user.username)}`}
                  className={styles.friend}
                  aria-current={user.username === openName ? 'true' : undefined}
                >
                  <span className={`${styles.picture} ${user.is_online ? styles.isOnline : ''}`}>
                    <Avatar src={user.image_url} width={44} height={44} />
                  </span>
                  <strong className="truncate">
                    {user.username}
                    {!!user.is_online && <span className="visually-hidden">, {t('common.online')}</span>}
                  </strong>
                  <time dateTime={last?.timestamp}>{last && shortTime(last.timestamp)}</time>
                  <span className="truncate" dir="auto">
                    {!last
                      ? t('chat.noMessages')
                      : last.sender === me
                        ? t('chat.you', { message: last.message })
                        : last.message}
                  </span>
                  {unread > 0 && (
                    <b>
                      <span aria-hidden>{unread}</span>
                      <span className="visually-hidden">{t('friends.unread', { count: unread })}</span>
                    </b>
                  )}
                </Link>
              </li>
            );
          })}
        </ul>
        {shown.length === 0 && <p className="empty">{t('chat.noMatch')}</p>}
      </div>
      <div className={styles.conversation}>
        {open ? (
          <Conversation key={open.user.id} friend={open.user} me={me} messages={messages} send={send} act={act} />
        ) : (
          <section className={`panel ${styles.placeholder}`}>
            <p className="empty">{t(chosen ? 'chat.unavailable' : 'chat.pick')}</p>
          </section>
        )}
      </div>
    </div>
  );
}
