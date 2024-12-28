import { forwardRef } from 'react';
import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import type { Member, Party } from '@/lib/party';
import { t } from '@/lib/text';
import styles from './FriendList.module.css';

interface Friend {
  id: number;
  username: string;
  image_url: string;
  connected: boolean;
}

interface Props {
  friends: Friend[];
  members: Member[];
  invited: Party['invited'];
  /** Whether the party has a free place. */
  isOpen: boolean;
  isLost: boolean;
  onInvite: (username: string) => void;
}

/** The friends to play with, those who are online first. */
export default forwardRef<HTMLElement, Props>(function FriendList(
  { friends, members, invited, isOpen, isLost, onInvite },
  ref,
) {
  const online = friends.filter(({ connected }) => connected);
  const offline = friends.filter(({ connected }) => !connected);

  const line = (friend: Friend) => {
    const isIn = members.some(({ id }) => id === friend.id);
    const isInvited = invited.some(({ id }) => id === friend.id);
    return (
      <li key={friend.id} className={friend.connected ? '' : styles.offline}>
        <Avatar src={friend.image_url} width={36} height={36} />
        <Link href={`/profile/${encodeURIComponent(friend.username)}`} className="truncate">
          {friend.username}
        </Link>
        {isIn ? (
          <span className={styles.joined}>{t('lobby.inParty')}</span>
        ) : (
          friend.connected && (
            <button
              type="button"
              className="button quiet small"
              disabled={!isOpen || isInvited}
              aria-label={`${t(isInvited ? 'lobby.invited' : 'lobby.invite')} ${friend.username}`}
              onClick={() => onInvite(friend.username)}
            >
              {t(isInvited ? 'lobby.invited' : 'lobby.invite')}
            </button>
          )
        )}
      </li>
    );
  };

  return (
    <section ref={ref} className={`panel ${styles.panel}`} aria-labelledby="lobby-friends">
      <div className="panel-head">
        <h2 id="lobby-friends" className="panel-title">
          {t('lobby.friends')}
        </h2>
        <span className={styles.count}>
          {online.length} {t('lobby.online').toLowerCase()}
        </span>
      </div>
      {isLost && (
        <p className={styles.note} role="status">
          {t('lobby.offlineNote')}
        </p>
      )}
      {friends.length === 0 ? (
        <div className={styles.none}>
          <p className="empty">{t('lobby.noFriends')}</p>
          <Link href="/friends?tab=find" className="button quiet small">
            {t('lobby.findPlayers')}
          </Link>
        </div>
      ) : (
        <ul className={styles.list}>
          {online.length === 0 && <li className={styles.note}>{t('lobby.noneOnline')}</li>}
          {online.map(line)}
          {offline.length > 0 && <li className={styles.divider}>{t('lobby.offline')}</li>}
          {offline.map(line)}
        </ul>
      )}
    </section>
  );
});
