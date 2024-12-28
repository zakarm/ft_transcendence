import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import Slab from '@/components/Slab/Slab';
import slab from '@/components/Slab/Slab.module.css';
import Figures from '@/components/stats/Figures';
import RewardPanel from '@/components/MatchScreens/RewardPanel';
import end from '@/components/MatchScreens/MatchResult.module.css';
import { colorOf } from '@/lib/four/table';
import type { Four } from '@/lib/four/useFour';
import { characterOf } from '@/lib/game/characters';
import { playSound } from '@/lib/sound';
import { formatDuration, formatHits, formatSpeed } from '@/lib/stats';
import { t, type TextKey } from '@/lib/text';
import styles from './Result.module.css';

const BANNER_MS = 1700;

/** The end of a match: this player's place, then everybody's, and where to go next. */
export default function Result({ match, onSearch }: { match: Four; onSearch?: () => void }) {
  const { result, players, seat, mode, reward, rematch, send } = match;
  const [isBanner, setIsBanner] = useState(true);
  const place = (result?.placing.indexOf(seat) ?? 0) + 1;
  const won = place === 1;
  const word = won ? t('match.result.victory') : t(`four.place.${place}` as TextKey);

  useEffect(() => {
    playSound(won ? 'victory' : 'defeat');
    const timer = setTimeout(() => setIsBanner(false), BANNER_MS);
    return () => clearTimeout(timer);
  }, []);
  // The table is gone, and with it the place of the keyboard
  const details = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!isBanner) details.current?.focus({ preventScroll: true });
  }, [isBanner]);

  if (!result) return null;
  const me = players.find((player) => player.seat === seat);
  const character = characterOf(me?.character);
  const look = won ? end.won : end.lost;
  const color = character && ({ '--color': character.color } as React.CSSProperties);

  if (isBanner)
    return (
      <div className={`${end.banner} ${look}`} style={color} role="status" onClick={() => setIsBanner(false)}>
        <div className={end.band}>
          <p className={won ? undefined : styles.placed}>{word}</p>
        </div>
      </div>
    );

  const { summary, placing } = result;
  const people = players.filter((player) => !player.is_computer);
  const isPractice = mode === 'computer';
  const asked = rematch.seats.includes(seat);
  const takenBy = (other: number) =>
    summary.goals.filter((goal) => goal.last_hit === other && goal.seat !== other).length;
  const outAt = (other: number) =>
    summary.gave_up[other] ?? summary.goals.find((goal) => goal.seat === other && goal.lives === 0)?.seconds;

  return (
    <section ref={details} tabIndex={-1} className={`${slab.screen} ${look}`} aria-label={word}>
      <Slab character={me?.character} picture={me?.image_url} isDrained={!won} />
      <div className={slab.words}>
        <h2 className={`${end.word} ${won ? '' : styles.word}`}>{word}</h2>
        <table className={styles.places}>
          <thead>
            <tr>
              <th scope="col">{t('four.end.place')}</th>
              <th scope="col">{t('four.end.player')}</th>
              <th scope="col">{t('four.end.taken')}</th>
              <th scope="col">{t('four.end.lasted')}</th>
            </tr>
          </thead>
          <tbody>
            {placing.map((other, index) => {
              const player = players.find((one) => one.seat === other);
              return (
                <tr key={other} className={other === seat ? styles.me : undefined}>
                  <td className={index === 0 ? 'honor' : undefined}>{index + 1}</td>
                  <td>
                    <span className={styles.name} style={{ '--seat': colorOf(other, seat) } as React.CSSProperties}>
                      <span className="truncate">{player?.name}</span>
                      {characterOf(player?.character) && <small>{characterOf(player?.character)!.name}</small>}
                    </span>
                  </td>
                  <td>{takenBy(other)}</td>
                  <td>
                    {index === 0 ? formatDuration(summary.seconds) : formatDuration(outAt(other) ?? summary.seconds)}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {isPractice || people.length < 2 ? (
          <p className={end.note}>{t('match.result.practice')}</p>
        ) : (
          <RewardPanel reward={reward} />
        )}
        <Figures
          figures={[
            { label: t('match.result.rally'), value: formatHits(summary.longest_rally) },
            { label: t('match.result.speed'), value: formatSpeed(summary.top_ball_speed) },
            { label: t('match.result.time'), value: formatDuration(summary.seconds) },
          ]}
        />
        {!isPractice && rematch.isPossible && rematch.seats.length > 0 && (
          <p className={end.note} role="status">
            {t('four.end.rematchCount', { count: rematch.seats.length })}
          </p>
        )}
        <div className={end.actions}>
          {!isPractice && people.length > 1 && rematch.isPossible && (
            <button
              type="button"
              className="button hero"
              data-sound="confirm"
              disabled={asked}
              onClick={() => send('rematch')}
            >
              {t(asked ? 'four.end.rematchAsked' : 'match.result.rematch')}
            </button>
          )}
          {onSearch && (
            <button type="button" className={`button ${isPractice ? 'hero' : 'quiet'}`} onClick={onSearch}>
              {t(isPractice ? 'match.result.playAgain' : 'match.result.newMatch')}
            </button>
          )}
          {result.record_id && (
            <Link href={`/match/${result.record_id}`} className="button quiet">
              {t('stats.match.summary')}
            </Link>
          )}
          <Link href="/game" className="button quiet">
            {t(mode === 'private' ? 'lobby.back' : 'match.result.home')}
          </Link>
        </div>
      </div>
    </section>
  );
}
