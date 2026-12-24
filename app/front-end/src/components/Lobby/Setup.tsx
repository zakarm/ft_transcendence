import {
  ArenaId,
  arenaIds,
  arenaRule,
  arenas,
  arenaText,
  Style,
  styles as matchStyles,
  styleText,
} from '@/lib/game/arsenal';
import { Against, Mode, modes } from '@/lib/party';
import { t } from '@/lib/text';
import styles from './Setup.module.css';

interface Props {
  mode: Mode;
  style: Style;
  arena: ArenaId | null;
  onChoose: (change: { style?: Style; arena?: ArenaId | null }) => void;
  /** Null when there is nothing to choose: the party is who you play against. */
  against: Against | null;
  onChooseAgainst: (against: Against) => void;
  /** Only the host of a party can change it. */
  isLocked: boolean;
  /** Who the match is with. */
  text: string | null;
  /** The button to play. */
  children: React.ReactNode;
}

/** What to play: the style and the arena of the next match, beside the banners of who plays it. */
export default function Setup(props: Props) {
  const { mode, style, arena, onChoose, against, onChooseAgainst, isLocked, text, children } = props;

  const rivals = Object.keys(modes[mode].alone) as Against[];

  const rule = () => {
    if (style === 'classic') return t('matchChoice.lookOnly');
    if (!arena) return t('matchChoice.anyText');
    return arenaRule(arena, mode === 'hockey' ? 'hockey' : 'pong');
  };

  return (
    <div className={styles.setup}>
      <h2 className={styles.name}>{t(`lobby.mode.${mode}.name`)}</h2>
      <p className={styles.text}>{text}</p>

      {/* The level of the computer is chosen on the page of the match */}
      {against && rivals.length > 1 && (
        <fieldset className="segments">
          <legend className="visually-hidden">{t('lobby.against.label')}</legend>
          {rivals.map((id) => (
            <label key={id}>
              <input type="radio" name="against" checked={against === id} onChange={() => onChooseAgainst(id)} />
              {t(`lobby.against.${id}`)}
            </label>
          ))}
        </fieldset>
      )}

      <fieldset className="segments" disabled={isLocked}>
        <legend className="visually-hidden">{t('matchChoice.style')}</legend>
        {matchStyles.map((id) => (
          <label key={id}>
            <input type="radio" name="match-style" checked={style === id} onChange={() => onChoose({ style: id })} />
            {styleText(id).name}
          </label>
        ))}
      </fieldset>
      <fieldset className={styles.arenas} disabled={isLocked}>
        <legend className="visually-hidden">{t('matchChoice.arena')}</legend>
        {[null, ...arenaIds].map((id) => (
          <label
            key={id ?? 'any'}
            className={styles.arena}
            style={{ '--glow': id ? arenas[id].glow : 'var(--gold)' } as React.CSSProperties}
          >
            <input type="radio" name="match-arena" checked={arena === id} onChange={() => onChoose({ arena: id })} />
            <span>{id ? arenaText(id).name : t('matchChoice.any')}</span>
          </label>
        ))}
      </fieldset>
      <p className={styles.rule}>{rule()}</p>

      {children}
    </div>
  );
}
