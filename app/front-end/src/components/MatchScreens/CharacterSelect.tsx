import { useEffect } from 'react';
import ArsenalIcon from '@/components/ArsenalIcon';
import Slab from '@/components/Slab/Slab';
import slab from '@/components/Slab/Slab.module.css';
import { attackIcons, characters as looks } from '@/lib/game/arsenal';
import { characterOf, characters, favourite } from '@/lib/game/characters';
import { setMatchChoice } from '@/lib/game/matchChoice';
import { t } from '@/lib/text';
import styles from './CharacterSelect.module.css';
import Timer from './Timer';

interface Props {
  title?: string;
  /** The id of the chosen character. */
  chosen: string | null;
  locked?: boolean;
  onChoose: (id: string) => void;
  onLock: () => void;
  /** When the choice ends, on the clock of performance.now(). Practice has no limit. */
  endsAt?: number;
  /** Whether the opponent has chosen. Left out when there is nobody to wait for. */
  rivalLocked?: boolean;
  /** Somebody else at the same keyboard, whose choice is not kept for the next match. */
  isGuest?: boolean;
  /** Shown beside the button, such as a way back. */
  children?: React.ReactNode;
}

/** The player's character for the next match. It starts with the one they chose last. */
export default function CharacterSelect({
  title = t('match.select.title'),
  chosen,
  locked = false,
  onChoose,
  onLock,
  endsAt,
  rivalLocked,
  isGuest = false,
  children,
}: Props) {
  useEffect(() => {
    if (!chosen) onChoose(favourite());
  }, [chosen]);

  const character = characterOf(chosen) ?? characterOf(favourite())!;

  return (
    <form
      className={`${slab.screen} ${locked ? styles.locked : ''}`}
      onSubmit={(event) => {
        event.preventDefault();
        if (!isGuest) setMatchChoice({ character: character.id });
        onLock();
      }}
    >
      <Slab character={character.id} />

      <div className={slab.words}>
        <div className={styles.head}>
          {endsAt !== undefined && <Timer endsAt={endsAt} />}
          <h2 className={styles.title}>{title}</h2>
        </div>

        <div className={styles.about} aria-live="polite">
          <strong className={styles.name}>{character.name}</strong>
          <p className={styles.attack}>
            <ArsenalIcon path={attackIcons[looks[character.id].attack]} size={28} />
            <span>
              <b>{character.attack.name}</b> {character.attack.text}
            </span>
          </p>
        </div>

        <fieldset className={styles.roster} disabled={locked}>
          <legend className="visually-hidden">{title}</legend>
          {characters.map(({ id, name, image, color }) => (
            <label key={id} className={styles.tile} style={{ '--color': color } as React.CSSProperties}>
              <input
                type="radio"
                name="character"
                value={id}
                checked={id === character.id}
                onChange={() => onChoose(id)}
                data-sound="select"
              />
              <img src={image} alt="" />
              <span>{name}</span>
            </label>
          ))}
        </fieldset>

        <div className={styles.actions}>
          <button type="submit" className="button hero" disabled={locked} data-sound="confirm">
            {t(locked ? 'match.select.locked' : 'match.select.lock')}
          </button>
          {children}
          {rivalLocked !== undefined && (
            <p className={`${styles.rival} ${rivalLocked ? styles.ready : ''}`} role="status">
              {t(rivalLocked ? 'match.select.rivalLocked' : 'match.select.rivalChoosing')}
            </p>
          )}
        </div>
      </div>
    </form>
  );
}
