import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Dialogs } from '../shared/dialogs';
import { VisibleErrorHandler } from './error-handler';

describe('VisibleErrorHandler', () => {
  it('tells once about a crash and stays quiet about failed requests', () => {
    const error = vi.fn();
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    TestBed.configureTestingModule({
      providers: [VisibleErrorHandler, { provide: Dialogs, useValue: { error } }],
    });
    const handler = TestBed.inject(VisibleErrorHandler);
    handler.handleError(new HttpErrorResponse({ status: 500 }));
    handler.handleError(new Error('one'));
    handler.handleError(new Error('two'));
    expect(error).toHaveBeenCalledTimes(1);
    vi.restoreAllMocks();
  });
});
