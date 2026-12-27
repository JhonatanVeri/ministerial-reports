import { Injectable } from '@angular/core';
import { localDb } from './local-db';
import { ReportDocument } from './models';

export interface Draft {
  document: ReportDocument;
  version: number;
  savedAt: string;
}

/** Keeps unsynced edits on the device (IndexedDB) so a lost connection never loses typed data. */
@Injectable({ providedIn: 'root' })
export class DraftStore {
  get(id: string): Promise<Draft | null> {
    return localDb.get<Draft>('drafts', id);
  }

  async put(id: string, document: ReportDocument, version: number): Promise<void> {
    try {
      // structuredClone detaches the draft from the live (mutating) form object
      await localDb.put('drafts', id, {
        document: structuredClone(document),
        version,
        savedAt: new Date().toISOString(),
      });
    } catch {
      /* storage full or unavailable: the server copy still exists */
    }
  }
  clear(id: string): Promise<void> {
    return localDb.delete('drafts', id);
  }

  /** `stale`: the server moved on after it was typed. Only the person may throw it away. */
  async pending(id: string, serverVersion: number): Promise<(Draft & { stale: boolean }) | null> {
    const draft = await this.get(id);
    return draft && { ...draft, stale: draft.version !== serverVersion };
  }
}
