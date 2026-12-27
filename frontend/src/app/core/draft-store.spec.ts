import { TestBed } from '@angular/core/testing';
import { DraftStore } from './draft-store';
import { ReportDocument } from './models';

const doc = { place: 'x' } as ReportDocument;

describe('DraftStore', () => {
  it('returns a draft that started from the current server version', async () => {
    const store = TestBed.inject(DraftStore);
    await store.put('r1', doc, 3);
    const found = await store.pending('r1', 3);
    expect(found?.document.place).toBe('x');
    expect(found?.stale).toBe(false);
  });

  it('keeps a draft, marked as stale, when the server moved on', async () => {
    const store = TestBed.inject(DraftStore);
    await store.put('r2', doc, 3);
    expect((await store.pending('r2', 4))?.stale).toBe(true);
    expect(await store.get('r2')).not.toBeNull();
  });

  it('does not alias the live form object', async () => {
    const store = TestBed.inject(DraftStore);
    const live = { place: 'before' } as ReportDocument;
    await store.put('r3', live, 1);
    live.place = 'after';
    expect((await store.get('r3'))?.document.place).toBe('before');
  });
});
