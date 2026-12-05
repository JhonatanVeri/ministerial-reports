import { Routes } from '@angular/router';
import { hasRole, loggedIn } from './core/guards';
import { Login } from './features/auth/login';
import { SetPassword } from './features/auth/set-password';
import { ReportForm } from './features/reports/report-form';
import { ReportList } from './features/reports/report-list';
import { Overview } from './features/zonal/overview';

export const routes: Routes = [
  { path: 'login', component: Login },
  { path: 'activate', component: SetPassword },
  { path: 'reset', component: SetPassword },
  { path: '', canActivate: [loggedIn], component: ReportList, pathMatch: 'full' },
  { path: 'zone', canActivate: [loggedIn, hasRole('zonal')], component: Overview },
  { path: 'reports/:id', canActivate: [loggedIn], component: ReportForm },
  { path: '**', redirectTo: '' },
];
