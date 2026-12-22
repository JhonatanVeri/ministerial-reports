import { DestroyRef, Injectable, inject, signal } from '@angular/core';

/** Whether the device has a connection right now (the browser's own signal; the app also reacts to failed calls). */
@Injectable({ providedIn: 'root' })
export class Online {
  readonly online = signal(typeof navigator === 'undefined' ? true : navigator.onLine);

  constructor() {
    const on = () => this.online.set(true);
    const off = () => this.online.set(false);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    inject(DestroyRef).onDestroy(() => {
      window.removeEventListener('online', on);
      window.removeEventListener('offline', off);
    });
  }
}
