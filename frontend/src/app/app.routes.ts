import { ForgotPassword } from './features/auth/forgot-password';
import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';
import { AuthService } from './core/auth.service';
import { authenticated, hasRole, loggedIn } from './core/guards';
import { Privacy } from './features/auth/privacy';
import { Login } from './features/auth/login';
import { ErrorScreen } from './shared/error-screen';
import { Security } from './features/auth/security';
import { SetPassword } from './features/auth/set-password';
import { ReportForm } from './features/reports/report-form';
import { ReportList } from './features/reports/report-list';
import { AccessRequests } from './features/reports/access-requests';
import { Directory } from './features/reports/directory';
import { Overview } from './features/zonal/overview';
import { Historical } from './features/reports/historical';
import { Profile } from './features/auth/profile';

export const routes: Routes = [
  { path: 'login', component: Login },
  { path: 'privacy', canActivate: [authenticated], component: Privacy },
  { path: 'activate', component: SetPassword },
  { path: 'reset-password', component: SetPassword },
  { path: 'forgot-password', component: ForgotPassword },
  {
    path: '',
    pathMatch: 'full',
    canActivate: [loggedIn, () => inject(AuthService).user()?.role !== 'admin' || inject(Router).parseUrl('/admin')],
    component: ReportList,
  },
  { path: 'zone', canActivate: [loggedIn, hasRole('zonal')], component: Overview },
  {
    path: 'zone/dashboard',
    canActivate: [loggedIn, hasRole('zonal')],
    loadComponent: () => import('./features/zonal/dashboard').then((m) => m.Dashboard),
  },
  { path: 'historical', canActivate: [loggedIn, hasRole('pastor', 'zonal')], component: Historical },
  {
    path: 'zone/parameters',
    canActivate: [loggedIn, hasRole('zonal')],
    loadComponent: () => import('./features/zonal/parameters').then((m) => m.Parameters),
  },
  { path: 'directory', canActivate: [loggedIn, hasRole('pastor', 'zonal')], component: Directory },
  { path: 'access', canActivate: [loggedIn, hasRole('pastor', 'zonal')], component: AccessRequests },
  {
    path: 'admin',
    canActivate: [loggedIn, hasRole('admin', 'zonal')],
    loadComponent: () => import('./features/zonal/administration').then((m) => m.Administration),
  },
  { path: 'security', canActivate: [loggedIn, hasRole('admin')], component: Security },
  {
    path: 'profile',
    canActivate: [loggedIn],
    component: Profile,
  },
  {
    path: 'activity',
    canActivate: [loggedIn, hasRole('admin', 'zonal')],
    loadComponent: () => import('./features/zonal/activity').then((m) => m.Activity),
  },
  {
    path: 'system',
    canActivate: [loggedIn, hasRole('admin')],
    loadComponent: () => import('./features/zonal/system').then((m) => m.SystemStatus),
  },
  { path: 'reports/:id', canActivate: [loggedIn], component: ReportForm },
  { path: 'forbidden', component: ErrorScreen, data: { code: 403 } },
  { path: '**', component: ErrorScreen, data: { code: 404 } },
];
