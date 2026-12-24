type Listener = (message: string) => void;

let listener: Listener | undefined;

/**
 * Has a screen reader say something that only shows on the screen, such as a point in a match. It waits for the
 * sentence that is being read, so keep it short. Messages that are written on the page with role="status" don't need
 * it.
 */
export const announce = (message: string) => listener?.(message);

/** For the Announcer, which is on every page. */
export function onAnnounce(next: Listener) {
  listener = next;
  return () => {
    if (listener === next) listener = undefined;
  };
}
