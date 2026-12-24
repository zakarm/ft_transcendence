import Avatar from '@/components/Avatar/Avatar';
import { ArenaId, Style, arenaText } from '@/lib/game/arsenal';
import { characterOf } from '@/lib/game/characters';
import { colorOf } from '@/lib/four/table';
import type { FourPlayer } from '@/lib/four/useFour';
import { t } from '@/lib/text';
import styles from './Intro.module.css';

interface Props {
  players: FourPlayer[];
  /** The seat of this player. */
  viewer: number;
  arena: ArenaId;
  style: Style;
}

/** All four, right before the match, in the colors they have on the table. */
export default function Intro({ players, viewer, arena, style }: Props) {
  const { name, rule } = arenaText(arena);
  return (
    <div className={styles.screen} dir="ltr">
      <ol className={styles.players}>
        {players.map((player, index) => {
          const character = characterOf(player.character);
          const look = { '--color': character?.color, '--seat': colorOf(player.seat, viewer), '--index': index };
          return (
            <li key={player.seat} className={character ? undefined : styles.plain} style={look as React.CSSProperties}>
              {character ? (
                <img className={styles.portrait} src={character.cutout} alt="" />
              ) : (
                <Avatar className={styles.portrait} src={player.image_url} />
              )}
              <div className={styles.who}>
                <strong className={styles.name}>{player.name}</strong>
                <span className={styles.standing}>
                  {character && <span>{character.name}</span>}
                  <span>
                    {player.is_computer
                      ? t('match.versus.computer')
                      : t('match.versus.level', { level: Math.floor(player.level ?? 1) })}
                  </span>
                </span>
              </div>
            </li>
          );
        })}
      </ol>
      <p className={styles.arena}>
        <strong>{name}</strong>
        {style === 'arcade' && <span>{arena === 'tidegate' ? t('four.play.gate') : rule}</span>}
      </p>
    </div>
  );
}
