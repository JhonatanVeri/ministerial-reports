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

  /** A draft is only trusted if it started from the version the server still has. */
  async usable(id: string, serverVersion: number): Promise<Draft | null> {
    const draft = await this.get(id);
    if (!draft) return null;
    if (draft.version !== serverVersion) {
      await this.clear(id);
      return null;
    }
    return draft;
  }
}
