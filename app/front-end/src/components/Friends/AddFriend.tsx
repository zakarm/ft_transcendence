import { useEffect, useState } from 'react';
import Modal from 'react-bootstrap/Modal';
import Loader from '@/components/Loader/Loader';
import api from '@/lib/api';
import type { Friendship, Person } from '@/lib/friends';
import { t } from '@/lib/text';
import type { Act } from './Friends';
import { PersonRow } from './People';
import styles from './Friends.module.css';

interface Props {
  isOpen: boolean;
  /** Friends and open requests. */
  known: Friendship[];
  act: Act;
  onClose: () => void;
}

const pause = 250;

/** Finds players by the start of their name. */
export default function AddFriend({ isOpen, known, act, onClose }: Props) {
  const [search, setSearch] = useState('');
  const [found, setFound] = useState<Person[] | null>(null);
  const wanted = search.trim();

  useEffect(() => {
    setFound(null);
    if (!wanted) return;
    let isCurrent = true;
    const timer = setTimeout(async () => {
      const { data } = await api<Person[]>('user-search', 'POST', { username_search: wanted });
      if (isCurrent) setFound(Array.isArray(data) ? data : []);
    }, pause);
    return () => {
      isCurrent = false;
      clearTimeout(timer);
    };
  }, [wanted]);

  return (
    <Modal show={isOpen} onHide={onClose} onExited={() => setSearch('')} centered aria-labelledby="add-friend">
      <Modal.Header closeButton closeVariant="white">
        <h2 id="add-friend" className="panel-title">
          {t('friends.addFriend')}
        </h2>
      </Modal.Header>
      <Modal.Body className="p-4">
        <input
          className="text-input"
          type="search"
          autoFocus
          aria-label={t('friends.searchPlayers')}
          placeholder={t('friends.searchPlayers')}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <div className={styles.results} aria-live="polite">
          {!wanted ? (
            <p className="empty">{t('friends.searchHint')}</p>
          ) : !found ? (
            <Loader />
          ) : found.length === 0 ? (
            <p className="empty">{t('friends.noPlayer')}</p>
          ) : (
            <ul className={styles.people}>
              {found.map((person) => {
                const friendship = known.find(({ user }) => user.id === person.id);
                const note = friendship?.is_accepted
                  ? t('friends.isFriend')
                  : friendship && t(friendship.is_user_from ? 'friends.sent' : 'friends.received');
                return (
                  <PersonRow key={person.id} person={person} note={note}>
                    {!friendship && (
                      <button
                        type="button"
                        className="button small"
                        onClick={() => act('friends-add', person.username, t('friends.done.sent'))}
                      >
                        {t('friends.add')}
                      </button>
                    )}
                    {friendship && !friendship.is_accepted && !friendship.is_user_from && (
                      <button
                        type="button"
                        className="button small"
                        onClick={() =>
                          act('friends-accept', person.username, t('friends.done.nowFriend', { name: person.username }))
                        }
                      >
                        {t('friends.accept')}
                      </button>
                    )}
                  </PersonRow>
                );
              })}
            </ul>
          )}
        </div>
      </Modal.Body>
    </Modal>
  );
}
