'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import CharacterSelect from '@/components/MatchScreens/CharacterSelect';
import MatchResult from '@/components/MatchScreens/MatchResult';
import VersusIntro, { Fighter } from '@/components/MatchScreens/VersusIntro';
import Phrase, { Keys } from '@/components/Phrase/Phrase';
import PracticeMatch, { ComputerLevel } from '@/components/PongGame/PracticeMatch';
import gameStyles from '@/app/(app)/game/game.module.css';
import api from '@/lib/api';
import { favourite } from '@/lib/game/characters';
import { useMatchChoice } from '@/lib/game/matchChoice';
import type { MatchResult as Result, Scores } from '@/lib/game/messages';
import { t } from '@/lib/text';
import useStep from '@/lib/useStep';
import styles from './Computer.module.css';

const levels: ComputerLevel[] = ['easy', 'medium', 'hard'];

const computer = { image: '/assets/images/players/player-4.jpg', character: 'nulla' };

interface Props {
  game?: 'pong' | 'hockey';
  /** A visitor without an account. They start right away against the easiest computer. */
  isGuest?: boolean;
}

export default function Computer({ game = 'pong', isGuest = false }: Props) {
  const router = useRouter();
  const [me, setMe] = useState({
    name: isGuest ? t('guest.you') : t('common.you'),
    image: '/assets/images/gameProfiles/default_profile.png',
  });
  const { step, round, go: goTo } = useStep<'level' | 'character' | 'versus' | 'match'>(isGuest ? 'versus' : 'level');
  const [level, setLevel] = useState<ComputerLevel>(isGuest ? 'easy' : 'medium');
  const [character, setCharacter] = useState<string | null>(() => (isGuest ? favourite() : null));
  // A classic match has no characters
  const [{ style, arena }] = useMatchChoice();
  const isArcade = style === 'arcade';
  const [end, setEnd] = useState<{ result: Result; scores: Scores } | null>(null);

  useEffect(() => {
    if (isGuest) return;
    api<{ username: string; image_url: string | null }>('profile').then(({ ok, data }) => {
      if (ok && data) setMe((old) => ({ name: data.username, image: data.image_url || old.image }));
    });
  }, []);

  const go = (next: typeof step) => {
    setEnd(null);
    goTo(next);
  };

  const fighters: [Fighter, Fighter] = [
    { name: me.name, imageUrl: me.image, character: isArcade ? character : null },
    {
      name: t('common.computer'),
      imageUrl: computer.image,
      character: isArcade ? computer.character : null,
      note: t(`stats.level.${level}`),
    },
  ];

  if (step === 'level')
    return (
      <div className="page">
        <div className="page-head">
          <h1 className="page-title">{t('practice.title')}</h1>
          <button type="button" className="button quiet" onClick={() => router.push(isGuest ? '/' : '/game')}>
            {t('practice.back')}
          </button>
        </div>
        <div className={styles.layout}>
          <img className={styles.portrait} src={computer.image} alt="" />
          <div className={styles.levels}>
            {levels.map((value) => (
              <button
                key={value}
                type="button"
                className={`panel ${styles.level}`}
                onClick={() => {
                  setLevel(value);
                  go(isArcade ? 'character' : 'versus');
                }}
              >
                <strong>{t(`stats.level.${value}`)}</strong>
                <span>{t(game === 'hockey' ? `hockey.level.${value}` : `practice.${value}`)}</span>
              </button>
            ))}
            <p className={`by-touch ${styles.note}`}>
              {t(game === 'hockey' ? 'hockey.practiceTouch' : 'touch.practice')}
            </p>
            <p className={`by-key ${styles.note}`}>
              <Phrase
                text={game === 'hockey' ? 'hockey.practice' : 'practice.keys'}
                values={{
                  arrows: <Keys names={game === 'hockey' ? ['↑', '←', '↓', '→'] : ['↑', '↓']} />,
                  letters: <Keys names={['W', 'A', 'S', 'D']} />,
                  space: <Keys names={[t('common.space')]} />,
                }}
              />
            </p>
          </div>
        </div>
      </div>
    );

  if (step === 'character')
    return (
      <CharacterSelect chosen={character} onChoose={setCharacter} onLock={() => go('versus')}>
        <button type="button" className="button quiet" data-sound="back" onClick={() => go('level')}>
          {t('match.found.back')}
        </button>
      </CharacterSelect>
    );

  if (step === 'versus') return <VersusIntro fighters={fighters} arena={arena} style={style} game={game} />;

  return (
    <div className={gameStyles.arena}>
      <div className={gameStyles.fill}>
        <PracticeMatch
          key={round}
          game={game}
          isGuest={isGuest}
          match={{ mode: 'computer', level }}
          characters={isArcade ? [character!, computer.character] : undefined}
          players={[
            { name: me.name, imageUrl: me.image },
            { name: t('common.computer'), imageUrl: computer.image },
          ]}
          onEnd={(result, scores) => setEnd({ result, scores })}
        />
      </div>
      {end && (
        <MatchResult
          game={game}
          won={end.result.winnerSeat === 1}
          fighters={fighters}
          score={[end.scores.user1, end.scores.user2]}
          summary={end.result.summary}
          arena={arena}
          seat={1}
          note={t(isGuest ? 'guest.practice' : 'match.result.practice')}
        >
          {isGuest && (
            <Link href="/sign-up" className="button hero">
              {t('guest.createAccount')}
            </Link>
          )}
          <button type="button" className={`button ${isGuest ? '' : 'hero'}`} onClick={() => go('match')}>
            {t('match.result.playAgain')}
          </button>
          {isArcade && (
            <button type="button" className="button quiet" onClick={() => go('character')}>
              {t('match.result.changeCharacter')}
            </button>
          )}
          <button type="button" className="button quiet" onClick={() => go('level')}>
            {t('match.result.changeLevel')}
          </button>
          {end.result.recordId && (
            <Link href={`/match/${end.result.recordId}`} className="button quiet">
              {t('stats.match.summary')}
            </Link>
          )}
          {isGuest && (
            <Link href="/" className="button quiet" data-sound="back">
              {t('guest.home')}
            </Link>
          )}
        </MatchResult>
      )}
    </div>
  );
}
