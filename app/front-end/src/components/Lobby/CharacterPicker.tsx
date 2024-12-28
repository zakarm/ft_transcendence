import Modal from 'react-bootstrap/Modal';
import { characterText, CharacterId } from '@/lib/game/arsenal';
import { characters } from '@/lib/game/characters';
import { t } from '@/lib/text';
import styles from './CharacterPicker.module.css';

interface Props {
  show: boolean;
  chosen: CharacterId;
  onChoose: (id: CharacterId) => void;
  onClose: () => void;
}

/** Who stands on the player's banner. */
export default function CharacterPicker({ show, chosen, onChoose, onClose }: Props) {
  return (
    <Modal show={show} onHide={onClose} centered size="lg" aria-labelledby="character-title">
      <Modal.Header closeButton closeVariant="white">
        <Modal.Title id="character-title" as="h2" className="panel-title">
          {t('lobby.character')}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body className={styles.body}>
        <p>{t('lobby.characterNote')}</p>
        <div className={styles.roster}>
          {characters.map(({ id, name, image, color }) => (
            <button
              key={id}
              type="button"
              className={styles.tile}
              style={{ '--color': color } as React.CSSProperties}
              aria-pressed={id === chosen}
              onClick={() => {
                onChoose(id);
                onClose();
              }}
              data-sound="confirm"
              data-hover-sound
            >
              <img src={image} alt="" />
              <strong>{name}</strong>
              <span>{characterText(id).role}</span>
            </button>
          ))}
        </div>
      </Modal.Body>
    </Modal>
  );
}
