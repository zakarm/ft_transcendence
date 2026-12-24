import { attackKeys, isControl } from '@/lib/game/controls';

const ways: Record<string, [across: number, up: number]> = {
  ArrowUp: [0, 1],
  KeyW: [0, 1],
  ArrowDown: [0, -1],
  KeyS: [0, -1],
  ArrowLeft: [-1, 0],
  KeyA: [-1, 0],
  ArrowRight: [1, 0],
  KeyD: [1, 0],
};

interface Controls {
  /** Everything around the rink that also listens to a mouse or a finger. */
  area: HTMLElement;
  /** Keys: which way to go on the screen, or 0, 0 to stop. */
  onMove: (across: number, up: number) => void;
  /** A mouse points at a place on the screen. */
  onPoint: (x: number, y: number) => void;
  /** A finger moved by this much. */
  onDrag: (byX: number, byY: number) => void;
  onAttack: () => void;
  onPause: () => void;
}

/* A mouse leads the mallet to where it points and attacks with a click. A finger moves it from anywhere, so that the
   hand doesn't cover it. Returns a function that stops listening. */
export default function listenToMallet({ area, onMove, onPoint, onDrag, onAttack, onPause }: Controls) {
  let pressed: string[] = [];
  const apply = () => {
    const sum = (index: 0 | 1) => Math.sign(pressed.reduce((total, code) => total + ways[code][index], 0));
    onMove(sum(0), sum(1));
  };

  const press = (event: KeyboardEvent) => {
    const { code, repeat } = event;
    if (code === attackKeys.left || code === attackKeys.right) {
      // There, the keys type or press as usual
      if (event.target instanceof Element && event.target.closest('a, button, input, select, textarea')) return;
      if (!repeat) onAttack();
      return;
    }
    // The page behind the rink must not scroll
    if ((code in ways || code === 'Space') && !isControl(event)) event.preventDefault();
    if (!(code in ways) || pressed.includes(code)) return;
    pressed.push(code);
    apply();
  };
  const release = (event: KeyboardEvent) => {
    const { code } = event;
    if (code === 'Space' && !isControl(event)) onPause();
    if (!pressed.includes(code)) return;
    pressed = pressed.filter((key) => key !== code);
    apply();
  };
  // A key released in another window is never reported here
  const releaseAll = () => {
    if (!pressed.length) return;
    pressed = [];
    apply();
  };

  let finger: { id: number; x: number; y: number } | null = null;
  const touch = (event: PointerEvent) => {
    if (isControl(event)) return;
    if (event.pointerType === 'mouse') {
      if (event.button === 0) onAttack();
      return;
    }
    finger = { id: event.pointerId, x: event.clientX, y: event.clientY };
  };
  const move = ({ pointerType, pointerId, clientX: x, clientY: y }: PointerEvent) => {
    if (pointerType === 'mouse') onPoint(x, y);
    else if (finger?.id === pointerId) {
      onDrag(x - finger.x, y - finger.y);
      finger = { id: pointerId, x, y };
    }
  };
  const lift = ({ pointerId }: PointerEvent) => {
    if (finger?.id === pointerId) finger = null;
  };

  document.addEventListener('keydown', press);
  document.addEventListener('keyup', release);
  window.addEventListener('blur', releaseAll);
  area.addEventListener('pointerdown', touch);
  area.addEventListener('pointermove', move);
  window.addEventListener('pointerup', lift);
  window.addEventListener('pointercancel', lift);
  return () => {
    document.removeEventListener('keydown', press);
    document.removeEventListener('keyup', release);
    window.removeEventListener('blur', releaseAll);
    area.removeEventListener('pointerdown', touch);
    area.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', lift);
    window.removeEventListener('pointercancel', lift);
  };
}
