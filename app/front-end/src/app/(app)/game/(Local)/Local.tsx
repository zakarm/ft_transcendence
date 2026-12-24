'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import CharacterSelect from '@/components/MatchScreens/CharacterSelect';
import MatchResult from '@/components/MatchScreens/MatchResult';
import VersusIntro, { Fighter } from '@/components/MatchScreens/VersusIntro';
import PracticeMatch from '@/components/PongGame/PracticeMatch';
import { characterOf } from '@/lib/game/characters';
import { MatchChoice, getMatchChoice } from '@/lib/game/matchChoice';
import type { MatchResult as Result, Scores } from '@/lib/game/messages';
import { t } from '@/lib/text';
import useStep from '@/lib/useStep';
import styles from '@/app/(app)/game/game.module.css';

const defaultImage = '/assets/images/gameProfiles/default_profile.png';
const getNames = (): [string, string] => [
  t('common.playerNumber', { number: 1 }),
  t('common.playerNumber', { number: 2 }),
];

/** Two people at one keyboard. They choose their characters one after the other. */
export default function Local() {
  const names = getNames();
  const { step, round, go } = useStep<'first' | 'second' | 'versus' | 'match'>('first');
  const [first, setFirst] = useState<string | null>(null);
  const [second, setSecond] = useState<string | null>(null);
  const [end, setEnd] = useState<{ result: Result; scores: Scores } | null>(null);

  const [choice, setChoice] = useState<MatchChoice | null>(null);
  const isArcade = choice?.style === 'arcade';
  useEffect(() => {
    const kept = getMatchChoice();
    setChoice(kept);
    // A classic match has no characters
    if (kept.style === 'classic') go('versus');
  }, []);

  const start = (next: typeof step) => {
    setEnd(null);
    go(next);
  };

  if (!choice) return null;

  if (step === 'first')
    return (
      <CharacterSelect
        key="first"
        title={t('match.select.first')}
        chosen={first}
        onChoose={setFirst}
        onLock={() => go('second')}
      >
        <Link href="/game" className="button quiet">
          {t('match.found.back')}
        </Link>
      </CharacterSelect>
    );

  if (step === 'second')
    return (
      <CharacterSelect
        key="second"
        title={t('match.select.second')}
        chosen={second}
        isGuest
        onChoose={setSecond}
        onLock={() => go('versus')}
      >
        <button type="button" className="button quiet" data-sound="back" onClick={() => go('first')}>
          {t('match.found.back')}
        </button>
      </CharacterSelect>
    );

  const players: [Fighter, Fighter] = [
    { name: names[0], character: first },
    { name: names[1], character: second },
  ];
  // Seat 1 plays on the right
  if (step === 'versus')
    return <VersusIntro fighters={[players[1], players[0]]} arena={choice.arena} style={choice.style} />;

  const winner = end && end.result.winnerSeat - 1;
  const scores = end && [end.scores.user1, end.scores.user2];
  return (
    <div className={styles.arena}>
      <div className={styles.fill}>
        <PracticeMatch
          key={round}
          match={{ mode: 'local', ball_speed: 0, names }}
          characters={isArcade ? [first!, second!] : undefined}
          players={[
            { name: names[0], imageUrl: characterOf(first)?.image ?? defaultImage },
            { name: names[1], imageUrl: characterOf(second)?.image ?? defaultImage },
          ]}
          onEnd={(result, scores) => setEnd({ result, scores })}
        />
      </div>
      {end && winner !== null && scores && (
        <MatchResult
          won
          title={t('match.result.won', { name: names[winner] })}
          fighters={[players[winner], players[1 - winner]]}
          score={[scores[winner], scores[1 - winner]]}
          summary={end.result.summary}
          arena={choice?.arena}
          seat={winner === 1 ? 2 : 1}
        >
          <button type="button" className="button hero" onClick={() => start('match')}>
            {t('match.result.rematch')}
          </button>
          {isArcade && (
            <button type="button" className="button quiet" onClick={() => start('first')}>
              {t('match.result.changeCharacter')}
            </button>
          )}
          <Link href="/game" className="button quiet">
            {t('match.result.otherGame')}
          </Link>
        </MatchResult>
      )}
    </div>
  );
}
