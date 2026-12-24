'use client';

import { useEffect, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { toast } from 'react-toastify';
import { useFriends } from '@/components/mainContainer';
import type { CharacterId } from '@/lib/game/arsenal';
import { characters } from '@/lib/game/characters';
import { getMatchChoice, setMatchChoice, useMatchChoice } from '@/lib/game/matchChoice';
import { Against, Choice, isMode, ladderOf, Member, Mode, modeIds, modes } from '@/lib/party';
import { playSound } from '@/lib/sound';
import { t, type TextKey } from '@/lib/text';
import LastMatches from '@/components/stats/LastMatches';
import CharacterPicker from './CharacterPicker';
import FriendList from './FriendList';
import ModePicker from './ModePicker';
import PartyStage from './PartyStage';
import RankPanel from './RankPanel';
import Rules from './Rules';
import Setup from './Setup';
import useParty from './useParty';
import styles from './Lobby.module.css';

const MODE_KEY = 'lobby-mode';
const AGAINST_KEY = 'lobby-against';

// Private windows can refuse to store. The lobby then opens on an online duel.
const kept = (key: string) => {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
};
const keep = (key: string, value: string) => {
  try {
    localStorage.setItem(key, value);
  } catch {}
};

const problemOf = (mode: Mode, players: number) => {
  const { size } = modes[mode];
  return players > size ? t('lobby.tooMany', { mode: t(`lobby.mode.${mode}.name`), count: size }) : null;
};

/** Where every match starts: who plays, and what. Alone, or with a party of up to four friends. */
export default function Lobby() {
  const router = useRouter();
  const address = useSearchParams();
  const { me: account, friends } = useFriends();
  const [invitation, setInvitation] = useState(() => {
    const id = address.get('party');
    return id ? { id } : null;
  });
  const [mode, setMode] = useState<Mode>('duel');
  const [setup, setSetup] = useMatchChoice();
  const [character, setCharacter] = useState<CharacterId | null>(null);
  const [isPicking, setIsPicking] = useState(false);
  const [showRules, setShowRules] = useState(false);
  const [isStarting, setIsStarting] = useState(false);
  const [wantedAgainst, setAgainst] = useState<Against>('online');
  const friendList = useRef<HTMLElement>(null);

  const { party, status, send, retry } = useParty(invitation, {
    onLaunch: (link) => {
      playSound('found');
      router.push(link);
    },
    onProblem: (problem) => {
      setIsStarting(false);
      toast.info(t(`lobby.problem.${problem}`), { toastId: problem });
    },
  });

  const keepMode = (next: Mode) => {
    setMode(next);
    keep(MODE_KEY, next);
  };
  const keepAgainst = (next: Against) => {
    setAgainst(next);
    keep(AGAINST_KEY, next);
  };

  // The address says what to do once. A reload then finds the player's own party.
  useEffect(() => {
    const [wantedParty, wantedMode] = [address.get('party'), address.get('mode')];
    if (wantedParty) setInvitation((last) => (last?.id === wantedParty ? last : { id: wantedParty }));
    if (isMode(wantedMode)) keepMode(wantedMode);
    if (wantedParty || wantedMode) window.history.replaceState(null, '', '/game');
  }, [address]);

  useEffect(() => {
    const [lastMode, lastAgainst] = [kept(MODE_KEY), kept(AGAINST_KEY)];
    if (!isMode(address.get('mode')) && isMode(lastMode)) setMode(lastMode);
    if (lastAgainst === 'computer' || lastAgainst === 'local') setAgainst(lastAgainst);
    setCharacter(getMatchChoice().character);
  }, []);

  // Whoever never chose a character gets one of their own, so that a new party doesn't look like quadruplets
  useEffect(() => {
    if (account && !getMatchChoice().character) choose(characters[account.id % characters.length].id);
  }, [account?.id, party?.id]);

  const isGuest = !!party && party.you !== party.host;
  const mine: Choice = { mode, style: setup.style, arena: setup.arena };
  const choice = isGuest ? party.choice : mine;

  // Everybody sees what the host chooses. A new host goes on with what the last one chose.
  const wasGuest = useRef(false);
  useEffect(() => {
    if (!party) return;
    if (isGuest) wasGuest.current = true;
    else if (wasGuest.current) {
      wasGuest.current = false;
      if (party.members.length > 1) {
        setMode(party.choice.mode);
        setSetup({ style: party.choice.style, arena: party.choice.arena });
      }
    } else send({ action: 'choose', ...mine });
  }, [party?.id, isGuest, mode, setup.style, setup.arena]);

  const myself: Member | null = account && {
    id: account.id,
    name: account.username,
    image_url: account.image_url,
    level: 0,
    crests: { pong: null, hockey: null },
    character,
    state: 'here',
  };
  const members = party?.members ?? (myself ? [myself] : []);
  const isAlone = members.length < 2;
  const host = members.find(({ id }) => id === party?.host);
  const absent = members.find(({ state }) => state !== 'here');
  const shown = choice.mode;
  // Not every game can be played against everybody
  const against = modes[shown].alone[wantedAgainst] ? wantedAgainst : 'online';

  const problem = problemOf(shown, members.length);
  const wait =
    isGuest && host
      ? t('lobby.waitHost', { name: host.name })
      : problem ?? (!isAlone && absent ? t('lobby.waitAway', { name: absent.name }) : null);

  const play = () => {
    if (isAlone) return router.push(modes[shown].alone[against]!);
    setIsStarting(true);
    // The answer takes everybody to the match. Without one, the button works again.
    setTimeout(() => setIsStarting(false), 5000);
    send({ action: 'start' });
  };

  const invite = (username: string) => {
    send({ action: 'invite', username });
    keepAgainst('online');
    // Choose a mode that has a place for them
    if (!isGuest && modes[shown].size <= members.length) {
      const bigger = modeIds.find((id) => modes[id].size > members.length);
      if (bigger) keepMode(bigger);
    }
  };

  const choose = (id: CharacterId) => {
    setMatchChoice({ character: id });
    setCharacter(id);
    send({ action: 'show_as', character: id });
  };

  if (status === 'moved')
    return (
      <div className={`page ${styles.moved}`} role="alert">
        <h1 className="page-title">{t('lobby.movedTitle')}</h1>
        <p>{t('lobby.moved')}</p>
        <button type="button" className="button" onClick={retry}>
          {t('lobby.useHere')}
        </button>
      </div>
    );

  return (
    <div className={`page ${styles.lobby}`}>
      <div className={`page-head ${styles.head}`}>
        <h1 className="page-title in-bar">{t('lobby.title')}</h1>
        <button type="button" className="button quiet small" onClick={() => setShowRules(true)}>
          {t('rulesPage.title')}
        </button>
      </div>

      <ModePicker chosen={shown} players={members.length} isLocked={isGuest} onChoose={keepMode} />

      <div className={styles.columns}>
        <PartyStage
          mode={shown}
          members={members}
          you={party?.you ?? account?.id ?? 0}
          host={isAlone ? null : party?.host ?? null}
          invited={party?.invited ?? []}
          rival={isAlone && against !== 'online' ? against : null}
          canInvite={!!party}
          isHost={!!party && !isGuest}
          onRemove={(id) => send({ action: 'remove', id })}
          onChange={() => setIsPicking(true)}
          onInvite={() => {
            friendList.current?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
            friendList.current?.querySelector<HTMLElement>('button:enabled, a')?.focus({ preventScroll: true });
          }}
        >
          <Setup
            mode={shown}
            style={choice.style}
            arena={choice.arena}
            onChoose={setSetup}
            against={isAlone ? against : null}
            onChooseAgainst={keepAgainst}
            isLocked={isGuest}
            text={
              isGuest && host
                ? t('lobby.setupHost', { name: host.name })
                : isAlone
                  ? t(`lobby.solo.${shown}.${against}` as TextKey)
                  : t(`lobby.together.${shown}`)
            }
          >
            <div className={styles.actions}>
              <button
                type="button"
                className="button hero"
                disabled={!!wait || isStarting || !members.length}
                onClick={play}
                data-sound="confirm"
              >
                {t(isStarting ? 'lobby.starting' : isAlone ? 'lobby.play' : 'lobby.start')}
              </button>
              {!isAlone && (
                <button
                  type="button"
                  className={`button quiet ${styles.leave}`}
                  onClick={() => send({ action: 'leave' })}
                  data-sound="back"
                >
                  {t('lobby.leave')}
                </button>
              )}
              <p className={styles.note} role="status">
                {wait}
              </p>
            </div>
          </Setup>
        </PartyStage>

        <FriendList
          ref={friendList}
          friends={friends}
          members={members}
          invited={party?.invited ?? []}
          isOpen={!!party && members.length < party.size}
          isLost={status === 'lost'}
          onInvite={invite}
        />
      </div>

      <div className={styles.about}>
        <LastMatches title={t('stats.lastMatches.title')} all="/profile?tab=statistics" />
        <RankPanel game={ladderOf(shown)} />
      </div>

      <CharacterPicker
        show={isPicking}
        chosen={character ?? characters[0].id}
        onChoose={choose}
        onClose={() => setIsPicking(false)}
      />
      <Rules show={showRules} onClose={() => setShowRules(false)} />
    </div>
  );
}
