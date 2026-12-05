import { Injectable } from '@angular/core';
import { ReportDocument } from './models';

export interface Draft { document: ReportDocument; version: number; savedAt: string }

/** Keeps unsynced edits on the device so a lost connection never loses typed data. */
@Injectable({ providedIn: 'root' })
export class DraftStore {
  private key = (id: string) => `mr.draft.${id}`;

  get(id: string): Draft | null {
    try { return JSON.parse(localStorage.getItem(this.key(id)) ?? 'null'); } catch { return null; }
  }
  put(id: string, document: ReportDocument, version: number) {
    try {
      localStorage.setItem(this.key(id), JSON.stringify({ document, version, savedAt: new Date().toISOString() }));
    } catch { /* storage full or unavailable: the server copy still exists */ }
  }
  clear(id: string) { localStorage.removeItem(this.key(id)); }
  /** A draft is only trusted if it started from the version the server still has. */
  usable(id: string, serverVersion: number): Draft | null {
    const draft = this.get(id);
    if (!draft) return null;
    if (draft.version !== serverVersion) { this.clear(id); return null; }
    return draft;
  }
}
