import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService } from './auth.service';
import { Role } from './models';

/** Logged in, and the personal-data notice (Ley 1581 de 2012) has been accepted. */
export const loggedIn: CanActivateFn = () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  if (!auth.isLoggedIn()) return router.parseUrl('/login');
  return auth.user()?.data_notice_accepted_at ? true : router.parseUrl('/privacy');
};

export const authenticated: CanActivateFn = () => {
  const auth = inject(AuthService);
  return auth.isLoggedIn() || inject(Router).parseUrl('/login');
};

export const hasRole =
  (...roles: Role[]): CanActivateFn =>
  () => {
    const role = inject(AuthService).user()?.role;
    return (role && roles.includes(role)) || inject(Router).parseUrl('/forbidden');
  };
