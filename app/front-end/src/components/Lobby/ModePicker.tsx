import { Mode, modeIds, modes } from '@/lib/party';
import { t } from '@/lib/text';
import styles from './ModePicker.module.css';

interface Props {
  chosen: Mode;
  /** How many are in the party. Modes for fewer can't be chosen. */
  players: number;
  /** Only the host of a party chooses. */
  isLocked: boolean;
  onChoose: (mode: Mode) => void;
}

export default function ModePicker({ chosen, players, isLocked, onChoose }: Props) {
  return (
    <fieldset className={`${styles.modes} ${isLocked ? styles.locked : ''}`} disabled={isLocked}>
      <legend className="visually-hidden">{t('lobby.modes')}</legend>
      {modeIds.map((mode) => {
        const { size, image, focus } = modes[mode];
        const isFull = players > size;
        const limit = t('lobby.fits', { count: size });
        return (
          <label
            key={mode}
            className={styles.mode}
            title={isFull ? limit : undefined}
            data-hover-sound={isLocked || isFull ? undefined : true}
          >
            <input
              type="radio"
              name="lobby-mode"
              value={mode}
              checked={mode === chosen}
              disabled={isFull}
              onChange={() => onChoose(mode)}
              data-sound="select"
            />
            <img src={image} alt="" style={{ objectPosition: focus }} />
            <span className={styles.label}>
              <strong>{t(`lobby.mode.${mode}.name`)}</strong>
              <span>{isFull ? limit : t(`lobby.mode.${mode}.text`)}</span>
            </span>
          </label>
        );
      })}
    </fieldset>
  );
}
