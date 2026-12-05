import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService } from './auth.service';
import { Role } from './models';

export const loggedIn: CanActivateFn = () => {
  const auth = inject(AuthService);
  return auth.isLoggedIn() || inject(Router).parseUrl('/login');
};

export const hasRole = (...roles: Role[]): CanActivateFn => () => {
  const role = inject(AuthService).user()?.role;
  return (role && roles.includes(role)) || inject(Router).parseUrl('/');
};
