import { Injectable } from '@angular/core';
import { localDb } from './local-db';

/**
 * The last copy of what the person opened, kept on the device so it can be read again without a
 * connection. It is wiped with the rest of the device data when someone else signs in or signs out.
 */
@Injectable({ providedIn: 'root' })
export class OfflineCache {
  async put(key: string, value: unknown): Promise<void> {
    try {
      await localDb.put('cache', key, { value: structuredClone(value), savedAt: new Date().toISOString() });
    } catch {
      /* storage full or unavailable: reading offline is a convenience */
    }
  }
  async get<T>(key: string): Promise<{ value: T; savedAt: string } | null> {
    try {
      return await localDb.get<{ value: T; savedAt: string }>('cache', key);
    } catch {
      return null;
    }
  }
}
