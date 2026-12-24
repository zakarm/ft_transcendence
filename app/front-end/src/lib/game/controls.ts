/* Seen from the side of the table, the paddle on the right moves with the arrows up and down. Seen from its end, the same
   moves go right and left. The letters follow the arrows: W and D like up and right, S and A like down and left. */
const ARROWS: Record<string, number> = { ArrowDown: 1, ArrowLeft: 1, ArrowUp: -1, ArrowRight: -1 };
const LETTERS: Record<string, number> = { KeyS: 1, KeyA: 1, KeyW: -1, KeyD: -1 };

/** The key that uses the attack, next to the ones that move the paddle. One player alone can use both. */
export const attackKeys = { left: 'KeyE', right: 'Enter' } as const;

export type Side = 'left' | 'right';

interface Controls {
  /** Two people share the keyboard: W and S, or A and D, move the left paddle. Otherwise all keys move the right one. */
  shared: boolean;
  /** Called when a paddle starts, turns or stops: 1, -1 or 0. */
  onMove: (side: Side, direction: number) => void;
  onAttack: (side: Side) => void;
  onPause: () => void;
}

/* Something that has a use of its own for the keys that act in a match. */
export const isControl = ({ target }: Event) =>
  target instanceof Element && target.closest('button, input, select, textarea, summary') !== null;

/* Listens to the keyboard. The touch buttons press the same keys. Returns a function that stops listening. */
export default function listenToKeys({ shared, onMove, onAttack, onPause }: Controls) {
  const pressed: Record<Side, string[]> = { left: [], right: [] };
  const directions: Record<Side, number> = { left: 0, right: 0 };

  const sideOf = (code: string): Side | null => {
    if (code in ARROWS) return 'right';
    if (code in LETTERS) return shared ? 'left' : 'right';
    return null;
  };
  // The key pressed last wins
  const apply = (side: Side) => {
    const code = pressed[side][pressed[side].length - 1];
    const direction = code ? ARROWS[code] ?? LETTERS[code] : 0;
    if (direction === directions[side]) return;
    directions[side] = direction;
    onMove(side, direction);
  };

  const press = (event: KeyboardEvent) => {
    const { code, repeat } = event;
    if (code === attackKeys.left || code === attackKeys.right) {
      // There, the keys type or press as usual
      if (event.target instanceof Element && event.target.closest('a, button, input, select, textarea')) return;
      if (!repeat) onAttack(shared && code === attackKeys.left ? 'left' : 'right');
      return;
    }
    const side = sideOf(code);
    // The page behind the table must not scroll
    if ((side || code === 'Space') && !isControl(event)) event.preventDefault();
    if (!side || pressed[side].includes(code)) return;
    pressed[side].push(code);
    apply(side);
  };
  const release = (event: KeyboardEvent) => {
    const { code } = event;
    if (code === 'Space' && !isControl(event)) onPause();
    const side = sideOf(code);
    if (!side) return;
    pressed[side] = pressed[side].filter((key) => key !== code);
    apply(side);
  };
  // A key released in another window is never reported here
  const releaseAll = () => {
    pressed.left = [];
    pressed.right = [];
    apply('left');
    apply('right');
  };

  document.addEventListener('keydown', press);
  document.addEventListener('keyup', release);
  window.addEventListener('blur', releaseAll);
  return () => {
    document.removeEventListener('keydown', press);
    document.removeEventListener('keyup', release);
    window.removeEventListener('blur', releaseAll);
  };
}
