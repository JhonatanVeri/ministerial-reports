import { TestBed } from '@angular/core/testing';
import { ReportDocument } from './models';
import { DraftStore } from './draft-store';

const doc = { place: 'x' } as ReportDocument;

describe('DraftStore', () => {
  beforeEach(() => localStorage.clear());

  it('returns a draft that started from the current server version', () => {
    const store = TestBed.inject(DraftStore);
    store.put('r1', doc, 3);
    expect(store.usable('r1', 3)?.document.place).toBe('x');
  });

  it('discards a draft when the server moved on', () => {
    const store = TestBed.inject(DraftStore);
    store.put('r1', doc, 3);
    expect(store.usable('r1', 4)).toBeNull();
    expect(store.get('r1')).toBeNull();
  });
});
