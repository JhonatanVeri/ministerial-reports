import { HttpEvent, HttpInterceptorFn } from '@angular/common/http';
import { Observable, finalize, shareReplay } from 'rxjs';

const running = new Map<string, Observable<HttpEvent<unknown>>>();

/** A second click while the same change is still on its way gets that answer instead of repeating it. */
export const singleFlightInterceptor: HttpInterceptorFn = (req, next) => {
  if (req.method === 'GET' || req.body instanceof FormData) return next(req);
  const key = `${req.method} ${req.urlWithParams} ${JSON.stringify(req.body)}`;
  let shared = running.get(key);
  if (!shared) {
    shared = next(req).pipe(
      finalize(() => running.delete(key)),
      shareReplay({ bufferSize: 1, refCount: false }),
    );
    running.set(key, shared);
  }
  return shared;
};
