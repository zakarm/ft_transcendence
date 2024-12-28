import { type FormEvent, type KeyboardEvent, Fragment, useEffect, useId, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import Dropdown from 'react-bootstrap/Dropdown';
import { FaChevronLeft } from 'react-icons/fa6';
import { IoSend } from 'react-icons/io5';
import { RxDotsVertical } from 'react-icons/rx';
import Crest from '@/components/Crest/Crest';
import { type Career, type CareerMatch, type CareerMatches, careerPath } from '@/lib/career';
import type { Message, Person } from '@/lib/friends';
import { arenaText } from '@/lib/game/arsenal';
import challenge from '@/lib/game/challenge';
import usePageData from '@/lib/pageData';
import { rankName } from '@/lib/ranks';
import { currentLocale, t } from '@/lib/text';
import type { Act } from './Friends';
import styles from './Conversation.module.css';

interface Props {
  friend: Person;
  me: string;
  /** All messages, also those with others. */
  messages: Message[];
  send: (receiver: string, message: string) => boolean;
  act: Act;
}

const longest = 512;

const timeOf = (timestamp: string) =>
  new Date(timestamp).toLocaleTimeString(currentLocale(), { hour: 'numeric', minute: '2-digit' });

function dayOf(timestamp: string) {
  const date = new Date(timestamp);
  const today = new Date();
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1);
  if (date.toDateString() === today.toDateString()) return t('common.today');
  if (date.toDateString() === yesterday.toDateString()) return t('common.yesterday');
  return date.toLocaleDateString(currentLocale(), {
    month: 'long',
    day: 'numeric',
    year: date.getFullYear() === today.getFullYear() ? undefined : 'numeric',
  });
}

/** What was said to one friend, and the latest matches against them in between. */
export default function Conversation({ friend, me, messages, send, act }: Props) {
  // The menu makes up a name of its own otherwise, and another one on the server
  const menuId = useId();
  const { id, username, image_url, is_online } = friend;
  const router = useRouter();
  const { data: career } = usePageData<Career>(careerPath(username));
  const { data: played } = usePageData<CareerMatches>(careerPath(null, '/matches'));
  const [text, setText] = useState('');
  const log = useRef<HTMLDivElement>(null);
  const rank = career?.ranks.find(({ game }) => game === 'pong')?.crest;
  const profile = `/profile/${encodeURIComponent(username)}`;

  const lines = useMemo(() => {
    const said = messages
      .filter(({ sender, receiver }) => sender === username || receiver === username)
      .map((message) => ({ key: `message ${message.message_id}`, at: message.timestamp, message, match: null }));
    if (!said.length) return [];
    // Older matches than the first message would only push the chat down
    const first = Date.parse(said[0].at);
    const matches = (played?.matches ?? [])
      .filter(({ others, date }) => others.length === 1 && others[0].username === username && Date.parse(date) > first)
      .map((match) => ({ key: `match ${match.match_id}`, at: match.date, message: null, match }));
    return [...said, ...matches].sort((one, other) => Date.parse(one.at) - Date.parse(other.at));
  }, [messages, played, username]);

  useEffect(() => {
    if (log.current) log.current.scrollTop = log.current.scrollHeight;
  }, [lines]);

  const submit = (event: FormEvent | KeyboardEvent) => {
    event.preventDefault();
    if (text.trim() && send(username, text.trim())) setText('');
  };

  return (
    <section className={`panel ${styles.conversation}`} aria-label={t('access.chat.log', { name: username })}>
      <header className={styles.head}>
        <Link href="/friends" replace className={`icon-button ${styles.back}`} aria-label={t('friends.back')}>
          <FaChevronLeft />
        </Link>
        <Crest src={image_url} gold={false} className={styles.crest} />
        <div className={styles.who}>
          <Link href={profile} className="truncate">
            {username}
          </Link>
          <span className={is_online ? styles.online : undefined}>
            {t(is_online ? 'common.online' : 'common.offline')}
            {rank && `, ${rankName(rank)}`}
          </span>
        </div>
        <button type="button" className="button small" disabled={!is_online} onClick={() => challenge(id, router.push)}>
          {t('friends.challenge')}
        </button>
        <Dropdown align="end">
          <Dropdown.Toggle
            id={menuId}
            as="button"
            type="button"
            bsPrefix="icon-button"
            aria-label={t('friends.moreOptions', { name: username })}
          >
            <RxDotsVertical />
          </Dropdown.Toggle>
          <Dropdown.Menu popperConfig={{ strategy: 'fixed' }}>
            <Dropdown.Item as={Link} href={profile}>
              {t('friends.viewProfile')}
            </Dropdown.Item>
            <Dropdown.Item
              as="button"
              type="button"
              onClick={() => act('friends-remove', username, t('friends.done.noFriend', { name: username }))}
            >
              {t('friends.removeFriend')}
            </Dropdown.Item>
            <Dropdown.Item
              as="button"
              type="button"
              onClick={() => act('friends-block', username, t('friends.done.isBlocked', { name: username }))}
            >
              {t('friends.block')}
            </Dropdown.Item>
          </Dropdown.Menu>
        </Dropdown>
      </header>

      <div
        className={styles.log}
        ref={log}
        role="log"
        tabIndex={0}
        aria-label={t('access.chat.log', { name: username })}
      >
        {lines.length === 0 && <p className="empty">{t('chat.hello')}</p>}
        {lines.map(({ key, at, message, match }, index) => {
          const day = dayOf(at);
          return (
            <Fragment key={key}>
              {(index === 0 || day !== dayOf(lines[index - 1].at)) && <p className={styles.day}>{day}</p>}
              {match && <Result match={match} />}
              {message && (
                <div className={`${styles.message} ${message.sender === me ? styles.mine : ''}`}>
                  <p dir="auto">
                    <span className="visually-hidden">
                      {message.sender === me ? t('access.chat.you') : message.sender}:{' '}
                    </span>
                    {message.message}
                  </p>
                  <time dateTime={at}>{timeOf(at)}</time>
                </div>
              )}
            </Fragment>
          );
        })}
      </div>

      <form className={styles.composer} onSubmit={submit}>
        <textarea
          className="text-input"
          dir={text ? 'auto' : undefined}
          rows={1}
          placeholder={t('chat.writeTo', { name: username })}
          aria-label={t('chat.message')}
          maxLength={longest}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => event.key === 'Enter' && !event.shiftKey && submit(event)}
        />
        <button type="submit" className="button" aria-label={t('chat.send')}>
          <IoSend aria-hidden />
        </button>
      </form>
    </section>
  );
}

function Result({ match: { match_id, game, won, score, others, arena } }: { match: CareerMatch }) {
  return (
    <Link href={`/match/${match_id}`} className={`${styles.match} ${won ? '' : styles.lost}`}>
      <span className={`result ${won ? 'win' : 'loss'}`}>{t(won ? 'stats.result.win' : 'stats.result.loss')}</span>
      <strong>{`${score}–${others[0].score}`}</strong>
      <span>
        {arena
          ? t('chat.matchIn', { game: t(`career.game.${game}`), arena: arenaText(arena).name })
          : t(`career.game.${game}`)}
      </span>
    </Link>
  );
}
