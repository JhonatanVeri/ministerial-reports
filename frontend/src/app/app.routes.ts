import { HelpPage } from './features/help/help-page';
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
import { Administration } from './features/zonal/administration';
import { Overview } from './features/zonal/overview';
import { Dashboard } from './features/zonal/dashboard';
import { Historical } from './features/reports/historical';
import { Parameters } from './features/zonal/parameters';
import { Profile } from './features/auth/profile';
import { Activity } from './features/zonal/activity';
import { SystemStatus } from './features/zonal/system';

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
  { path: 'zone/dashboard', canActivate: [loggedIn, hasRole('zonal')], component: Dashboard },
  { path: 'historical', canActivate: [loggedIn, hasRole('pastor', 'zonal')], component: Historical },
  { path: 'zone/parameters', canActivate: [loggedIn, hasRole('zonal')], component: Parameters },
  { path: 'directory', canActivate: [loggedIn, hasRole('pastor', 'zonal')], component: Directory },
  { path: 'access', canActivate: [loggedIn, hasRole('pastor', 'zonal')], component: AccessRequests },
  { path: 'admin', canActivate: [loggedIn, hasRole('admin', 'zonal')], component: Administration },
  { path: 'security', canActivate: [loggedIn, hasRole('admin', 'zonal')], component: Security },
  {
    path: 'profile',
    canActivate: [loggedIn],
    component: Profile,
  },
  {
    path: 'activity',
    canActivate: [loggedIn, hasRole('admin', 'zonal')],
    component: Activity,
  },
  {
    path: 'system',
    canActivate: [loggedIn, hasRole('admin')],
    component: SystemStatus,
  },
  { path: 'help', canActivate: [loggedIn], component: HelpPage },
  { path: 'reports/:id', canActivate: [loggedIn], component: ReportForm },
  { path: 'forbidden', component: ErrorScreen, data: { code: 403 } },
  { path: '**', component: ErrorScreen, data: { code: 404 } },
];
