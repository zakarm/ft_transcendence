'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import Modal from 'react-bootstrap/Modal';
import { IoAdd, IoTrashOutline } from 'react-icons/io5';
import { toast } from 'react-toastify';
import ErrorScreen from '@/components/ErrorScreen/ErrorScreen';
import Loader from '@/components/Loader/Loader';
import NavBar from '@/components/NavBar/NavBar';
import TournamentCard from '@/components/TournamentCard/TournamentCard';
import { LocalTournamentForm } from '@/components/TournamentForm/localForm';
import { RemoteTournamentForm } from '@/components/TournamentForm/remoteForm';
import TournamentOngoing from '@/components/TournamentOngoing/tournamentOngoing';
import { errorFor } from '@/lib/errors';
import type { LocalTournamentProps } from '@/lib/game/Tournament';
import usePageData from '@/lib/pageData';
import { formatDay, formatNumber, type Highlights, highlightsPath } from '@/lib/stats';
import { t } from '@/lib/text';
import { useTimeZone } from '@/lib/timeZone';
import styles from './Tournaments.module.css';

const SEATS = 8;
const STORAGE_KEY = 'tournaments';

interface Tournament {
  tournament_id: number;
  tournament_name: string;
  tournament_start: string;
  /** Null until somebody won. */
  tournament_end: string | null;
  image_url: string;
  participantsJoined: number;
  /** Null for a deleted account. */
  creator: string | null;
}

interface Answer {
  all_tournaments: Tournament[];
  my_tournaments: Tournament[];
}

const tabs = ['open', 'ongoing', 'completed', 'mine'] as const;
type Tab = (typeof tabs)[number];

const stateOf = ({ tournament_end, participantsJoined }: Tournament) =>
  tournament_end ? 'finished' : participantsJoined < SEATS ? 'open' : 'ongoing';

const isNamed = (name: string, wanted: string) => name.toLowerCase().includes(wanted.trim().toLowerCase());

function readLocal(): LocalTournamentProps[] {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]');
  } catch (error) {
    toast.error(t('tournaments.cleared'));
    localStorage.removeItem(STORAGE_KEY);
    return [];
  }
}

/** The tournaments played on this device alone, which no server knows. */
function useLocalTournaments() {
  const [list, setList] = useState<LocalTournamentProps[]>([]);

  useEffect(() => {
    const read = () => setList(readLocal());
    read();
    window.addEventListener('storage', read);
    return () => window.removeEventListener('storage', read);
  }, []);

  const remove = (name: string) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(readLocal().filter((one) => one.tournament_name !== name)));
    setList(readLocal());
  };
  return { list, remove, reload: () => setList(readLocal()) };
}

export default function Tournaments() {
  const { data, status, failed, reload } = usePageData<Answer>('tournaments');
  const local = useLocalTournaments();
  const [tab, setTab] = useState<Tab>('open');
  const [wanted, setWanted] = useState('');
  const [watched, setWatched] = useState('');
  const [isCreating, setIsCreating] = useState(false);
  const live = useRef<HTMLDivElement>(null);
  const timeZone = useTimeZone();

  if (failed) return <ErrorScreen code={errorFor(status)} />;

  const all = data?.all_tournaments ?? [];
  const lists: Record<Tab, Tournament[]> = {
    open: all.filter((one) => stateOf(one) === 'open'),
    ongoing: all.filter((one) => stateOf(one) === 'ongoing'),
    completed: all.filter((one) => stateOf(one) === 'finished').reverse(),
    mine: data?.my_tournaments ?? [],
  };
  // A name is looked for everywhere, because nobody knows which tab a tournament is on
  const shown = (wanted ? all : lists[tab]).filter(({ tournament_name: name }) => isNamed(name, wanted));
  const shownLocal = (wanted || tab === 'mine' ? local.list : []).filter(({ tournament_name: name }) =>
    isNamed(name, wanted),
  );
  const none = wanted ? 'search' : tab;

  const about = ({ creator, tournament_start: start, tournament_end: end }: Tournament) => {
    const date = formatDay(end ?? start, timeZone, false);
    if (end) return t('tournaments.finished', { date });
    return creator ? t('tournaments.by', { name: creator, date }) : date;
  };

  return (
    <div className={`page ${styles.page}`}>
      <section
        className="panel gilded crowned page-hero"
        style={{ '--art': "url('/assets/images/art/tournament.jpg')" } as React.CSSProperties}
      >
        <div>
          <h1 className={`page-title ${styles.title}`}>
            <span className="visually-hidden">{t('tournaments.title')}: </span>
            {t('tournaments.hero.first')} <span>{t('tournaments.hero.second')}</span>
          </h1>
          <p className={styles.lead}>{t('tournaments.hero.text')}</p>
          <button type="button" className="button" onClick={() => setIsCreating(true)}>
            <IoAdd aria-hidden /> {t('tournaments.create')}
          </button>
        </div>
      </section>

      <div className={styles.bar}>
        <NavBar
          tabs={tabs}
          label={(id) => t(`tournaments.tab.${id}`)}
          counts={{ open: lists.open.length }}
          open={tab}
          onChange={(next) => {
            setTab(next);
            setWanted('');
          }}
        />
        <input
          className="text-input"
          type="search"
          placeholder={t('tournaments.search')}
          aria-label={t('tournaments.search')}
          value={wanted}
          onChange={(event) => setWanted(event.target.value)}
        />
      </div>

      {!data ? (
        <Loader label={t('tournaments.loading')} />
      ) : (
        <>
          {tab === 'ongoing' && !wanted && lists.ongoing.length > 0 && (
            <div ref={live} className={styles.live}>
              <TournamentOngoing pageUrl={watched || String(lists.ongoing[0].tournament_id)} />
            </div>
          )}
          {shown.length + shownLocal.length === 0 && <p className="empty">{t(`tournaments.none.${none}`)}</p>}
          <div className={styles.cards}>
            {shown.map((one) => {
              const state = stateOf(one);
              const id = String(one.tournament_id);
              const page = `/game/Tournament/${id}`;
              return (
                <TournamentCard
                  key={id}
                  id={one.tournament_id}
                  name={one.tournament_name}
                  about={about(one)}
                  joined={one.participantsJoined}
                  image={one.image_url}
                  state={state}
                >
                  {state === 'open' && (
                    <Link href={page} className="button">
                      {t('tournaments.join')}
                    </Link>
                  )}
                  {state === 'finished' && (
                    <Link href={`${page}/results`} className="button quiet">
                      {t('tournament.results')}
                    </Link>
                  )}
                  {state === 'ongoing' && (
                    <>
                      <button
                        type="button"
                        className="button"
                        onClick={() => {
                          setWanted('');
                          setTab('ongoing');
                          setWatched(id);
                          live.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
                        }}
                      >
                        {t('tournaments.watch')}
                      </button>
                      <Link href={page} className="button quiet">
                        {t('tournaments.rejoin')}
                      </Link>
                    </>
                  )}
                </TournamentCard>
              );
            })}
            {shownLocal.map((one) => {
              const index = local.list.indexOf(one);
              return (
                <TournamentCard
                  key={one.tournament_name}
                  id={index + 4}
                  name={one.tournament_name}
                  about={t('tournaments.onDevice')}
                  joined={one.Participants}
                  image={one.tournamentImage}
                  state="local"
                >
                  <Link href={`/game/LocalTournament/${index}`} className="button">
                    {t('tournaments.open')}
                  </Link>
                  <button
                    type="button"
                    className="icon-button"
                    aria-label={t('tournaments.deleteName', { name: one.tournament_name })}
                    title={t('tournaments.delete')}
                    onClick={() => local.remove(one.tournament_name)}
                  >
                    <IoTrashOutline />
                  </button>
                </TournamentCard>
              );
            })}
            <button type="button" className={styles.create} onClick={() => setIsCreating(true)}>
              <IoAdd aria-hidden />
              <strong>{t('tournaments.createOwn')}</strong>
              <span>{t('tournaments.createWhere')}</span>
            </button>
            <Cups />
          </div>
        </>
      )}

      <Create
        show={isCreating}
        onClose={() => setIsCreating(false)}
        onCreated={(isLocal) => {
          setIsCreating(false);
          setWanted('');
          setTab('mine');
          if (isLocal) local.reload();
          else reload();
        }}
      />
    </div>
  );
}

/** How far the player got so far. */
function Cups() {
  const { data } = usePageData<Highlights>(highlightsPath());
  if (!data) return null;
  const { played, semi_finals, finals, won } = data.tournaments;
  const rows = [
    ['stats.page.tournamentsPlayed', played],
    ['stats.page.semiFinals', semi_finals],
    ['stats.page.finals', finals],
    ['stats.page.tournamentsWon', won],
  ] as const;

  return (
    <section className={`panel gilded crowned ${styles.cups}`} aria-labelledby="your-cups">
      <h2 id="your-cups" className="panel-title">
        {t('tournaments.cups')}
      </h2>
      <dl>
        {rows.map(([name, value]) => (
          <div key={name}>
            <dt>{t(name)}</dt>
            <dd>{formatNumber(value)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

interface CreateProps {
  show: boolean;
  onClose: () => void;
  onCreated: (isLocal: boolean) => void;
}

function Create({ show, onClose, onCreated }: CreateProps) {
  const [where, setWhere] = useState<'online' | 'local'>('online');

  return (
    <Modal show={show} onHide={onClose} centered scrollable aria-labelledby="create-title">
      <Modal.Header closeButton closeVariant="white">
        <Modal.Title id="create-title" as="h2" className="panel-title">
          {t('tournaments.create')}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body className={styles.form}>
        <fieldset className="segments">
          <legend className="visually-hidden">{t('tournaments.create')}</legend>
          {(['online', 'local'] as const).map((id) => (
            <label key={id}>
              <input type="radio" name="tournament-where" checked={where === id} onChange={() => setWhere(id)} />
              {t(`tournaments.where.${id}`)}
            </label>
          ))}
        </fieldset>
        <p>{t(`tournaments.whereText.${where}`)}</p>
        {where === 'online' ? (
          <RemoteTournamentForm onCreated={() => onCreated(false)} />
        ) : (
          <LocalTournamentForm onCreated={() => onCreated(true)} />
        )}
      </Modal.Body>
    </Modal>
  );
}
