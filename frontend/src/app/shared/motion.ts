import { ApplicationRef, inject } from '@angular/core';

/**
 * Returns a function that runs a UI change as a cross-fade between the old and the new screen, using the
 * browser's View Transitions. Browsers without it (or people who asked for less motion) just get the change.
 */
export function injectCrossfade(): (update: () => void) => void {
  const app = inject(ApplicationRef);
  return (update) => {
    const doc = document as Document & { startViewTransition?: (cb: () => void) => unknown };
    const calm = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (!doc.startViewTransition || calm) return update();
    doc.startViewTransition(() => {
      update();
      app.tick(); // render the new state before the browser takes the "after" picture
    });
  };
}
