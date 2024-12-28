import Modal from 'react-bootstrap/Modal';
import { orbIds, orbText } from '@/lib/game/arsenal';
import { t } from '@/lib/text';
import styles from './Rules.module.css';

export default function Rules({ show, onClose }: { show: boolean; onClose: () => void }) {
  return (
    <Modal show={show} onHide={onClose} centered scrollable size="lg" aria-labelledby="rules-title">
      <Modal.Header closeButton closeVariant="white">
        <Modal.Title id="rules-title" as="h2" className="panel-title">
          {t('rulesPage.title')}
        </Modal.Title>
      </Modal.Header>
      <Modal.Body className={styles.rules}>
        <section>
          <h3>{t('rulesPage.scoring')}</h3>
          <p>{t('rulesPage.scoringText')}</p>
        </section>
        <section>
          <h3>{t('rulesPage.controls')}</h3>
          <p className="by-touch">{t('rules.touch')}</p>
          <dl className={`by-key ${styles.keys}`}>
            <div>
              <dt>{t('rulesPage.player1')}</dt>
              <dd>
                <kbd>↑</kbd> <kbd>↓</kbd>
              </dd>
            </div>
            <div>
              <dt>{t('rulesPage.player2')}</dt>
              <dd>
                <kbd>W</kbd> <kbd>S</kbd> {t('common.or')} <kbd>A</kbd> <kbd>D</kbd>
              </dd>
            </div>
            <div>
              <dt>{t('rulesPage.computer')}</dt>
              <dd>
                <kbd>↑</kbd> <kbd>↓</kbd> {t('common.or')} <kbd>W</kbd> <kbd>S</kbd> {t('common.or')} <kbd>A</kbd>{' '}
                <kbd>D</kbd>
              </dd>
            </div>
            <div>
              <dt>{t('rulesPage.online')}</dt>
              <dd>
                <kbd>←</kbd> <kbd>→</kbd>
              </dd>
            </div>
            <div>
              <dt>{t('rules.attackKeys')}</dt>
              <dd>
                <kbd>{t('common.enter')}</kbd> {t('common.or')} <kbd>E</kbd>
              </dd>
            </div>
            <div>
              <dt>{t('rulesPage.pause')}</dt>
              <dd>
                <kbd>{t('common.space')}</kbd>
              </dd>
            </div>
          </dl>
        </section>
        <section>
          <h3>{t('rules.arcade')}</h3>
          <p>{t('rules.attacks')}</p>
          <p>{t('rules.orbs')}</p>
          <ul>
            {orbIds.map((id) => (
              <li key={id}>
                {orbText(id).name}: {orbText(id).text}
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h3>{t('lobby.mode.hockey.name')}</h3>
          <p>{t('hockey.rules')}</p>
          <p>{t('hockey.hold')}</p>
          <dl className={styles.keys}>
            <div>
              <dt>{t('hockey.move')}</dt>
              <dd className="by-key">
                {t('hockey.moveMouse')} <kbd>↑</kbd> <kbd>←</kbd> <kbd>↓</kbd> <kbd>→</kbd> {t('common.or')}{' '}
                <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd>
              </dd>
              <dd className="by-touch">{t('hockey.moveTouch')}</dd>
            </div>
            <div>
              <dt>{t('hockey.attack')}</dt>
              <dd className="by-key">
                {t('hockey.attackClick')} <kbd>{t('common.enter')}</kbd> {t('common.or')} <kbd>E</kbd>
              </dd>
              <dd className="by-touch">{t('hockey.attackTouch')}</dd>
            </div>
          </dl>
        </section>
        <section>
          <h3>{t('rulesPage.pauses')}</h3>
          <p>{t('rulesPage.pausesText')}</p>
        </section>
        <section>
          <h3>{t('rulesPage.tournaments')}</h3>
          <p>{t('rulesPage.tournamentsText')}</p>
        </section>
      </Modal.Body>
    </Modal>
  );
}
