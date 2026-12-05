import { provideHttpClient } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router, UrlTree, provideRouter } from '@angular/router';
import { AuthService } from './auth.service';
import { hasRole, loggedIn } from './guards';

const run = (guard: typeof loggedIn) =>
  TestBed.runInInjectionContext(() => guard({} as never, {} as never));

describe('route guards', () => {
  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({ providers: [provideRouter([]), provideHttpClient()] });
  });

  it('sends anonymous visitors to the login page', () => {
    const result = run(loggedIn) as UrlTree;
    expect(TestBed.inject(Router).serializeUrl(result)).toBe('/login');
  });

  it('only lets the allowed roles in', () => {
    localStorage.setItem('mr.session', JSON.stringify({ token: 't', user: { role: 'pastor' } }));
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({ providers: [provideRouter([]), provideHttpClient()] });
    expect(TestBed.inject(AuthService).user()?.role).toBe('pastor');
    expect(run(hasRole('pastor'))).toBe(true);
    expect(run(hasRole('zonal')) instanceof UrlTree).toBe(true);
  });
});
