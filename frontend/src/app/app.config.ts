import { provideHttpClient, withInterceptors } from '@angular/common/http';
import {
  ApplicationConfig,
  ErrorHandler,
  provideAppInitializer,
  isDevMode,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import { provideRouter, withViewTransitions } from '@angular/router';
import { provideServiceWorker } from '@angular/service-worker';
import { watchForUpdates } from './core/app-updates';
import { VisibleErrorHandler } from './core/error-handler';
import { authInterceptor } from './core/auth.interceptor';
import { singleFlightInterceptor } from './core/single-flight.interceptor';
import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    { provide: ErrorHandler, useClass: VisibleErrorHandler },
    provideAppInitializer(watchForUpdates),
    provideRouter(routes, withViewTransitions()),
    provideHttpClient(withInterceptors([singleFlightInterceptor, authInterceptor])),
    provideServiceWorker('ngsw-worker.js', {
      enabled: !isDevMode(),
      registrationStrategy: 'registerWhenStable:30000',
    }),
  ],
};
