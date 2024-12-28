import Avatar from '@/components/Avatar/Avatar';
import RankEmblem from '@/components/RankEmblem/RankEmblem';
import { ArenaId, arenaRule, arenaText, Style } from '@/lib/game/arsenal';
import { characterOf } from '@/lib/game/characters';
import type { Rank } from '@/lib/ranks';
import { t } from '@/lib/text';
import styles from './VersusIntro.module.css';

export interface Fighter {
  name: string;
  imageUrl?: string | null;
  character?: string | null;
  level?: number | null;
  /** 0 for a player without a ranked match. */
  rank?: number | null;
  crest?: Rank | null;
  /** Instead of a level and a rank. */
  note?: string;
}

interface Props {
  /** The player on this side of the screen, then their opponent. */
  fighters: [Fighter, Fighter];
  arena?: ArenaId | null;
  /** Only the arcade style has arena rules. */
  style?: Style;
  game?: 'pong' | 'hockey';
}

/** Both players, right before the match. */
export default function VersusIntro({ fighters, arena, style = 'arcade', game = 'pong' }: Props) {
  return (
    <div
      className={styles.screen}
      dir="ltr"
      role="img"
      aria-label={t('match.versus.label', { first: fighters[0].name, second: fighters[1].name })}
    >
      {fighters.map((fighter, index) => (
        <Side key={index} fighter={fighter} side={index === 0 ? styles.first : styles.second} />
      ))}
      <p className={styles.versus}>{t('common.versus')}</p>
      {arena && (
        <p className={styles.arena}>
          <strong>{arenaText(arena).name}</strong>
          {style === 'arcade' && <span>{arenaRule(arena, game)}</span>}
        </p>
      )}
    </div>
  );
}

function Side({ fighter, side }: { fighter: Fighter; side: string }) {
  const { name, imageUrl, level, rank, crest, note } = fighter;
  const character = characterOf(fighter.character);
  const standing = note ? [note] : [];
  if (level != null) standing.push(t('match.versus.level', { level: Math.floor(level) }));
  if (rank != null) standing.push(rank ? t('match.versus.rank', { rank }) : t('match.versus.unranked'));

  return (
    <section
      className={`${styles.side} ${side} ${character ? '' : styles.plain}`}
      style={character && ({ '--color': character.color } as React.CSSProperties)}
    >
      {character ? (
        <img className={styles.portrait} src={character.cutout} alt="" />
      ) : (
        <Avatar className={styles.portrait} src={imageUrl} />
      )}
      <div className={styles.who}>
        {crest !== undefined && <RankEmblem rank={crest} className={styles.emblem} />}
        <div className={styles.text}>
          <strong className={styles.name}>{name}</strong>
          <span className={styles.standing}>
            {character && <span>{character.name}</span>}
            {standing.map((item) => (
              <span key={item}>{item}</span>
            ))}
          </span>
        </div>
      </div>
    </section>
  );
}
