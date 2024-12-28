'use client';

import { useEffect } from 'react';
import { toast } from 'react-toastify';
import { playSound, SoundName, soundNames } from '@/lib/sound';

const controls = [
  'a[href], button, summary, select, input[type="checkbox"], input[type="radio"]',
  '[role="button"], [role="tab"], [role="option"], [role="menuitem"], [role="menuitemradio"]',
].join();
const disabled = ':disabled, [aria-disabled="true"]';
/* Crossing a list quickly makes a few ticks, not one for each row. */
const POINT_GAP_MS = 50;

const isSound = (name: string): name is SoundName => (soundNames as string[]).includes(name);

/** Which sound a press makes. "data-sound" on the control, or around it, names another one, or "none". */
function soundOf(control: Element): SoundName | undefined {
  const chosen = control.closest<HTMLElement>('[data-sound]')?.dataset.sound;
  if (chosen !== undefined) return isSound(chosen) ? chosen : undefined;
  if (control.matches('input, [role="switch"]')) return 'toggle';
  if (control.matches('.btn-close, .toast-close')) return 'back';
  if (control.matches('.button:not(.quiet)')) return 'confirm';
  return 'select';
}

/** Gives every control and message its sound, so that pages don't have to. */
export default function InterfaceSounds() {
  useEffect(() => {
    // While it is captured, because some menus stop the click from going further
    const onClick = (event: MouseEvent) => {
      const control = (event.target as Element).closest?.(controls);
      if (!control || control.matches(disabled)) return;
      const name = soundOf(control);
      if (name) playSound(name);
    };
    let pointedAt = 0;
    const onPointerOver = (event: PointerEvent) => {
      if (event.pointerType !== 'mouse' || event.buttons) return;
      const target = (event.target as Element).closest?.(`[data-hover-sound], ${controls}`);
      if (!target || target.contains(event.relatedTarget as Node | null) || target.matches(disabled)) return;
      if (event.timeStamp - pointedAt < POINT_GAP_MS) return;
      pointedAt = event.timeStamp;
      playSound(target.matches('[data-hover-sound]') ? 'hover' : 'point');
    };
    document.addEventListener('click', onClick, true);
    document.addEventListener('pointerover', onPointerOver);
    const stopListening = toast.onChange(({ status, type }) => {
      if (status !== 'added') return;
      playSound(type === 'success' || type === 'error' ? type : 'message');
    });
    return () => {
      document.removeEventListener('click', onClick, true);
      document.removeEventListener('pointerover', onPointerOver);
      stopListening();
    };
  }, []);

  return null;
}
