'use client';

import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { t } from '@/lib/text';
import styles from './Hints.module.css';

interface Hint {
  text: string;
  anchor: Element;
  /** A field that was filled in wrong, rather than a name or an explanation. */
  problem: boolean;
}

/** Browsers explain a wrong field in their own language, which can be another one than that of the page. */
function problemOf({ validity, validationMessage }: HTMLInputElement) {
  if (validity.valueMissing) return t('field.missing');
  return validity.typeMismatch ? t('field.email') : validationMessage;
}

const delay = 400;
const gap = 8;

/** A title often repeats a name in full. That only helps where the name is cut short, or hidden to save room. */
const needsHint = (element: HTMLElement, title: string) => {
  const parts = [element, ...Array.from(element.querySelectorAll<HTMLElement>('*'))];
  const name = parts.filter((part) => part.textContent?.toLowerCase().includes(title.toLowerCase())).pop();
  // Names kept for screen readers alone are one pixel wide
  return !name || name.offsetWidth <= 1 || (name.clientWidth > 0 && name.scrollWidth > name.clientWidth);
};

/**
 * Draws what the browser would otherwise draw in its own style: the "title" of anything on the page, and the
 * message of a form field that is not filled in right. Pages keep using "title" and "required" as usual.
 */
export default function Hints() {
  const [hint, setHint] = useState<Hint | null>(null);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    // The element whose title is put away, so that the browser doesn't show it too
    let titled: { element: HTMLElement; title: string } | undefined;
    let announced = false;

    const leave = () => {
      clearTimeout(timer);
      if (titled && !titled.element.hasAttribute('title')) titled.element.setAttribute('title', titled.title);
      titled = undefined;
      setHint((current) => (current?.problem ? current : null));
    };

    const onPointerOver = (event: PointerEvent) => {
      const target = event.target as Element;
      if (titled?.element.contains(target)) return;
      leave();
      if (event.pointerType !== 'mouse') return;
      const element = target.closest?.<HTMLElement>('[title]');
      const title = element?.title;
      if (!element || !title) return;
      titled = { element, title };
      element.removeAttribute('title');
      if (!needsHint(element, title)) return;
      timer = setTimeout(() => setHint({ text: title, anchor: element, problem: false }), delay);
    };

    const onInvalid = (event: Event) => {
      event.preventDefault();
      // Every wrong field reports itself. Only the first one is shown, like browsers do.
      if (announced) return;
      announced = true;
      setTimeout(() => (announced = false));
      const field = event.target as HTMLInputElement;
      field.focus();
      setHint({ text: problemOf(field), anchor: field, problem: true });
    };

    const clear = () => {
      leave();
      setHint(null);
    };
    const onKeyDown = (event: KeyboardEvent) => event.key === 'Escape' && clear();
    // With a keyboard, the name of an icon shows at once. The title stays, for screen readers.
    const onFocusIn = ({ target }: FocusEvent) => {
      const element = target as HTMLElement;
      if (element.title && element.matches(':focus-visible') && needsHint(element, element.title))
        setHint({ text: element.title, anchor: element, problem: false });
    };
    const onFocusOut = () => setHint(null);

    document.addEventListener('pointerover', onPointerOver);
    document.documentElement.addEventListener('pointerleave', leave);
    document.addEventListener('invalid', onInvalid, true);
    document.addEventListener('pointerdown', clear, true);
    document.addEventListener('input', clear, true);
    document.addEventListener('focusin', onFocusIn);
    document.addEventListener('focusout', onFocusOut);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      leave();
      document.removeEventListener('pointerover', onPointerOver);
      document.documentElement.removeEventListener('pointerleave', leave);
      document.removeEventListener('invalid', onInvalid, true);
      document.removeEventListener('pointerdown', clear, true);
      document.removeEventListener('input', clear, true);
      document.removeEventListener('focusin', onFocusIn);
      document.removeEventListener('focusout', onFocusOut);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  // Goes under what it explains, or above when there is no room
  useLayoutEffect(() => {
    if (!hint || !box.current) return;
    const { style, offsetWidth, offsetHeight } = box.current;
    const place = () => {
      // The page may take the element away under the pointer, for example when a menu closes
      if (!hint.anchor.isConnected) return setHint(null);
      const anchor = hint.anchor.getBoundingClientRect();
      const left = hint.problem ? anchor.left : anchor.left + (anchor.width - offsetWidth) / 2;
      const below = anchor.bottom + gap;
      const top = below + offsetHeight > window.innerHeight - gap ? anchor.top - gap - offsetHeight : below;
      style.left = `${Math.max(gap, Math.min(left, window.innerWidth - offsetWidth - gap))}px`;
      style.top = `${Math.max(gap, top)}px`;
    };
    place();
    // Focusing a wrong field can scroll the page to it
    document.addEventListener('scroll', place, true);
    const watch = setInterval(place, 300);
    return () => {
      document.removeEventListener('scroll', place, true);
      clearInterval(watch);
    };
  }, [hint]);

  if (!hint) return null;
  return (
    <div
      ref={box}
      key={hint.text}
      className={`${styles.hint} ${hint.problem ? styles.problem : ''}`}
      role={hint.problem ? 'alert' : 'tooltip'}
    >
      {hint.text}
    </div>
  );
}
