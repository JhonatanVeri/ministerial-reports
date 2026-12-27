import { HttpErrorResponse } from '@angular/common/http';
import { ErrorHandler, Injectable, Injector, inject } from '@angular/core';
import { Dialogs } from '../shared/dialogs';

const QUIET_MS = 30_000;

/** An unexpected failure is said on screen, at most once every half minute. */
@Injectable()
export class VisibleErrorHandler implements ErrorHandler {
  private injector = inject(Injector);
  private said = -QUIET_MS;

  handleError(error: unknown) {
    console.error(error);
    // failed requests are handled where they are made
    if (error instanceof HttpErrorResponse || Date.now() - this.said < QUIET_MS) return;
    this.said = Date.now();
    this.injector.get(Dialogs).error('Algo salió mal. Si la pantalla queda a medias, recárgala.');
  }
}
