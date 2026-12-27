import { Injectable, inject, signal } from '@angular/core';
import { Dialogs } from '../shared/dialogs';
import { ApiService } from './api.service';
import { localDb } from './local-db';

const REJECTED = [400, 404, 409, 413, 415, 422];

interface Pending {
  reportId: string;
  lineType: 'service' | 'expense';
  lineId: string;
  file: File;
}

/** Receipts picked while offline wait on the device and are sent when the connection returns. */
@Injectable({ providedIn: 'root' })
export class UploadQueue {
  private api = inject(ApiService);
  private dialogs = inject(Dialogs);
  private flushing = false;
  /** Bumps whenever something enters or leaves the queue. */
  readonly changes = signal(0);

  async add(reportId: string, lineType: 'service' | 'expense', lineId: string, file: File) {
    await localDb.put('uploads', crypto.randomUUID(), { reportId, lineType, lineId, file } satisfies Pending);
    this.changes.update((n) => n + 1);
  }
  async pending(reportId: string, lineId?: string): Promise<number> {
    const all = await localDb.entries<Pending>('uploads');
    return all.filter(([, p]) => p.reportId === reportId && (!lineId || p.lineId === lineId)).length;
  }
  /** Sends queued receipts; returns how many were uploaded. Failed ones stay queued. */
  async flush(reportId: string): Promise<number> {
    if (this.flushing) return 0;
    this.flushing = true;
    let sent = 0;
    const rejected: string[] = [];
    try {
      for (const [key, p] of await localDb.entries<Pending>('uploads')) {
        if (p.reportId !== reportId) continue;
        try {
          await new Promise<void>((resolve, reject) =>
            this.api
              .upload(p.reportId, p.file, p.lineType, p.lineId)
              .subscribe({ next: () => resolve(), error: reject }),
          );
          await localDb.delete('uploads', key);
          sent++;
        } catch (e) {
          // These mean the server will never accept it (deleted row, bad file). Anything else,
          // such as an expired session, keeps the file for a later try.
          const status = (e as { status?: number }).status ?? 0;
          if (REJECTED.includes(status)) {
            await localDb.delete('uploads', key);
            rejected.push(p.file.name);
          }
        }
      }
    } finally {
      this.flushing = false;
      this.changes.update((n) => n + 1);
    }
    if (rejected.length)
      this.dialogs.error(
        `Estos comprobantes no se pudieron subir y hay que adjuntarlos de nuevo: ${rejected.join(', ')}`,
      );
    return sent;
  }
}
