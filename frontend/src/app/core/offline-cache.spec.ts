import { TestBed } from '@angular/core/testing';
import { OfflineCache } from './offline-cache';

describe('OfflineCache', () => {
  it('returns what was stored, with when it was saved', async () => {
    const cache = TestBed.inject(OfflineCache);
    await cache.put('report:1', { place: 'La Laguna' });
    const hit = await cache.get<{ place: string }>('report:1');
    expect(hit?.value.place).toBe('La Laguna');
    expect(hit?.savedAt).toBeTruthy();
  });

  it('knows nothing about what was never stored', async () => {
    expect(await TestBed.inject(OfflineCache).get('missing')).toBeNull();
  });

  it('does not alias the live object', async () => {
    const cache = TestBed.inject(OfflineCache);
    const live = { place: 'before' };
    await cache.put('report:2', live);
    live.place = 'after';
    expect((await cache.get<{ place: string }>('report:2'))?.value.place).toBe('before');
  });
});
