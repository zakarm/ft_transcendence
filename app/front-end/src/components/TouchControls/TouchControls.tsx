import { IoCaretBack, IoCaretDown, IoCaretForward, IoCaretUp, IoPause } from 'react-icons/io5';
import { t } from '@/lib/text';
import styles from './TouchControls.module.css';

type Way = 'up' | 'down' | 'left' | 'right';

interface Props {
  /** Which way the player's paddle moves on the screen. Without it, there is only the button to pause. */
  keys?: 'ArrowUp ArrowDown' | 'ArrowLeft ArrowRight';
  /** Two people share the screen. The one on the left then gets buttons for the letter keys. */
  shared?: boolean;
}

const icons = { up: IoCaretUp, down: IoCaretDown, left: IoCaretBack, right: IoCaretForward };
const arrows: Record<Way, string> = { up: 'ArrowUp', down: 'ArrowDown', left: 'ArrowLeft', right: 'ArrowRight' };
const letters: Record<Way, string> = { up: 'KeyW', down: 'KeyS', left: 'KeyA', right: 'KeyD' };

const press = (type: 'keydown' | 'keyup', code: string) =>
  document.dispatchEvent(new KeyboardEvent(type, { code, bubbles: true }));

function Move({ way, code }: { way: Way; code: string }) {
  const Icon = icons[way];
  const release = () => press('keyup', code);
  return (
    <button
      type="button"
      className={styles.move}
      aria-label={t(`touch.${way}`)}
      onPointerDown={() => press('keydown', code)}
      onPointerUp={release}
      onPointerCancel={release}
      onPointerLeave={release}
      onContextMenu={(event) => event.preventDefault()}
    >
      <Icon aria-hidden />
    </button>
  );
}

/** On-screen buttons for touch screens. They press the same keys as a keyboard. */
export default function TouchControls({ keys, shared = false }: Props) {
  const ways: [Way, Way] | null = !keys ? null : keys === 'ArrowUp ArrowDown' ? ['up', 'down'] : ['left', 'right'];
  const pair = (codes: Record<Way, string>, player: number) => (
    <div className={styles.pair} role="group" aria-label={t('touch.player', { player })}>
      {ways?.map((way) => <Move key={way} way={way} code={codes[way]} />)}
    </div>
  );

  return (
    <div className={styles.controls} dir="ltr" data-sound="none">
      {shared ? pair(letters, 2) : ways && <Move way={ways[0]} code={arrows[ways[0]]} />}
      <button
        type="button"
        className={styles.pause}
        aria-label={t('touch.pause')}
        onClick={() => {
          press('keydown', 'Space');
          press('keyup', 'Space');
        }}
      >
        <IoPause aria-hidden />
      </button>
      {shared ? pair(arrows, 1) : ways && <Move way={ways[1]} code={arrows[ways[1]]} />}
    </div>
  );
}
