import Link from 'next/link';
import Avatar from '@/components/Avatar/Avatar';
import Loader from '@/components/Loader/Loader';
import type { Friendship, Person } from '@/lib/friends';
import { t } from '@/lib/text';
import type { Act } from './Friends';
import styles from './Friends.module.css';

interface RowProps {
  person: Person;
  note?: string;
  /** What you can do about them. */
  children: React.ReactNode;
}

export function PersonRow({ person: { username, image_url, is_online }, note, children }: RowProps) {
  return (
    <li>
      <span className={`${styles.picture} ${is_online ? styles.isOnline : ''}`}>
        <Avatar src={image_url} width={44} height={44} />
      </span>
      <div className={styles.who}>
        <Link href={`/profile/${encodeURIComponent(username)}`} className="truncate">
          {username}
        </Link>
        {note && <span>{note}</span>}
      </div>
      <div className={styles.buttons}>{children}</div>
    </li>
  );
}

export function Requests({ requests, act }: { requests: Friendship[]; act: Act }) {
  if (requests.length === 0) return <p className="empty">{t('friends.noRequests')}</p>;
  // Those that wait for you come first
  const sorted = [...requests].sort((one, other) => Number(one.is_user_from) - Number(other.is_user_from));
  return (
    <ul className={styles.people}>
      {sorted.map(({ user, is_user_from }) =>
        is_user_from ? (
          <PersonRow key={user.id} person={user} note={t('friends.sent')}>
            <button
              type="button"
              className="button quiet small"
              onClick={() => act('friends-remove', user.username, t('friends.done.cancelled'))}
            >
              {t('friends.cancelRequest')}
            </button>
          </PersonRow>
        ) : (
          <PersonRow key={user.id} person={user} note={t('friends.received')}>
            <button
              type="button"
              className="button small"
              onClick={() => act('friends-accept', user.username, t('friends.done.nowFriend', { name: user.username }))}
            >
              {t('friends.accept')}
            </button>
            <button
              type="button"
              className="button quiet small"
              onClick={() => act('friends-remove', user.username, t('friends.done.declined'))}
            >
              {t('friends.decline')}
            </button>
          </PersonRow>
        ),
      )}
    </ul>
  );
}

export function Blocked({ people, act }: { people: Friendship[] | null; act: Act }) {
  if (!people) return <Loader />;
  if (people.length === 0) return <p className="empty">{t('friends.noneBlocked')}</p>;
  return (
    <ul className={styles.people}>
      {people.map(({ user }) => (
        <PersonRow key={user.id} person={user}>
          <button
            type="button"
            className="button quiet small"
            onClick={() =>
              act('friends-unblock', user.username, t('friends.done.isUnblocked', { name: user.username }))
            }
          >
            {t('friends.unblock')}
          </button>
        </PersonRow>
      ))}
    </ul>
  );
}
