import { useEffect, useRef } from 'react';
import ArsenalIcon from '@/components/ArsenalIcon';
import {
  AttackId,
  CharacterId,
  EffectId,
  FULL_ENERGY,
  OrbId,
  attackIcons,
  attackText,
  characters,
  effectColors,
  effectName,
} from '@/lib/game/arsenal';
import type { attackKeys } from '@/lib/game/controls';
import { announce } from '@/lib/announce';
import { playSound } from '@/lib/sound';
import { t } from '@/lib/text';
import styles from './Energy.module.css';

interface Props {
  character: CharacterId | null;
  energy: number;
  /** What works on this player now, or on the ball after their next hit. */
  effects: (EffectId | AttackId | OrbId)[];
  /** Only for a player at this keyboard. */
  attackKey?: (typeof attackKeys)[keyof typeof attackKeys];
  /** On a touch screen, the attack moves down to the player's thumbs. */
  floats?: 'center' | 'left' | 'right';
}

const press = (code: string) => document.dispatchEvent(new KeyboardEvent('keydown', { code, bubbles: true }));

/* Under a player's name: their attack, how far it is charged, and what works on them. */
export default function Energy({ character, energy, effects, attackKey, floats }: Props) {
  const isReady = energy === FULL_ENERGY;
  const isFirst = useRef(true);
  useEffect(() => {
    if (!isFirst.current && isReady && attackKey && character) {
      playSound('ready');
      announce(t('access.match.attackReady', { attack: attackText(characters[character].attack).name }));
    }
    isFirst.current = false;
  }, [isReady]);

  if (!character) return <div />;
  const { attack, color } = characters[character];
  const { name, text } = attackText(attack);

  return (
    <div className={styles.energy} style={{ '--power': color } as React.CSSProperties}>
      <button
        type="button"
        className={`${styles.attack} ${attackKey ? styles.mine : ''} ${floats ? `${styles.floats} ${styles[floats]}` : ''} ${isReady ? styles.ready : ''}`}
        disabled={!attackKey || !isReady}
        title={text}
        aria-label={`${t('match.attack', { attack: name })}. ${t('match.energy', { energy, full: FULL_ENERGY })}`}
        data-sound="none"
        onPointerDown={(event) => {
          // Keep the keyboard with the game
          event.preventDefault();
          if (attackKey) press(attackKey);
        }}
        onMouseDown={(event) => event.preventDefault()}
        onClick={(event) => {
          // From a keyboard or a screen reader, which don't point at anything
          if (attackKey && event.detail === 0) press(attackKey);
        }}
      >
        <ArsenalIcon path={attackIcons[attack]} />
        <span className={styles.name}>{name}</span>
        {attackKey && <kbd>{t(attackKey === 'KeyE' ? 'match.attackKey.left' : 'match.attackKey.right')}</kbd>}
        <span className={styles.charge} aria-hidden>
          {Array.from({ length: FULL_ENERGY }, (_, index) => (
            <i key={index} data-on={index < energy || undefined} />
          ))}
        </span>
      </button>
      <ul className={styles.effects}>
        {effects.map((id) => (
          <li key={id} style={{ '--power': effectColors[id] } as React.CSSProperties}>
            {effectName(id)}
          </li>
        ))}
      </ul>
    </div>
  );
}
