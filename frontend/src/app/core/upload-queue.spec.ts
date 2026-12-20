import { TestBed } from '@angular/core/testing';
import { throwError } from 'rxjs';
import { ApiService } from './api.service';
import { localDb } from './local-db';
import { UploadQueue } from './upload-queue';

describe('UploadQueue', () => {
  async function flushAgainst(status: number): Promise<number> {
    await localDb.clear('uploads');
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [{ provide: ApiService, useValue: { upload: () => throwError(() => ({ status })) } }],
    });
    const queue = TestBed.inject(UploadQueue);
    await queue.add('r1', 'expense', 'l1', new File(['x'], 'a.pdf'));
    await queue.flush('r1');
    return queue.pending('r1');
  }

  it('keeps the receipt when the session expired or the server is down', async () => {
    expect(await flushAgainst(401)).toBe(1);
    expect(await flushAgainst(503)).toBe(1);
  });

  it('drops a receipt the server will never accept', async () => {
    expect(await flushAgainst(415)).toBe(0);
  });
});
