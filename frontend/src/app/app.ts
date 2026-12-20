import { Component, inject, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { AuthService } from './core/auth.service';
import { Icon } from './shared/icon';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon],
  template: `
    @if (auth.user(); as u) {
      <div class="shell">
        <header class="topbar">
          <button type="button" class="icon-btn" (click)="open.set(!open())" [attr.aria-expanded]="open()">
            <app-icon [name]="open() ? 'close' : 'menu'" />
            <span class="sr-only">Menú</span>
          </button>
          <img src="logo.png" alt="" width="28" height="28" />
          <strong>ICC Distrito Nororiente</strong>
        </header>
        <aside class="side" [class.open]="open()">
          <div class="brand">
            <img src="logo-row.png" alt="Logo de la Iglesia Cuadrangular" width="540" height="120" />
            <strong>ICC<br />Distrito Nororiente</strong>
          </div>
          <nav aria-label="Principal">
            @if (u.role !== 'admin') {
              <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">
                <app-icon name="calendar" /> Reportes
              </a>
            }
            @if (u.role !== 'pastor') {
              <a routerLink="/admin" routerLinkActive="active"> <app-icon name="settings" /> Administración </a>
            }
            @if (u.role !== 'admin') {
              <a routerLink="/directory" routerLinkActive="active"> <app-icon name="users" /> Directorio </a>
              <a routerLink="/access" routerLinkActive="active"> <app-icon name="lock" /> Accesos </a>
              <a routerLink="/historical" routerLinkActive="active"> <app-icon name="history" /> Meses anteriores </a>
            }
            @if (u.role === 'zonal') {
              <a routerLink="/zone" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">
                <app-icon name="user" /> Mi zona
              </a>
              <a routerLink="/zone/dashboard" routerLinkActive="active"> <app-icon name="chart" /> Tablero </a>
              <a routerLink="/zone/parameters" routerLinkActive="active"> <app-icon name="sliders" /> Parámetros </a>
            }
            @if (u.role !== 'pastor') {
              <a routerLink="/security" routerLinkActive="active"> <app-icon name="shield" /> Seguridad </a>
            }
          </nav>
          <div class="who">
            <span class="name"><app-icon name="users" /> {{ u.full_name }}</span>
            <button type="button" class="secondary" (click)="auth.logout()"><app-icon name="logout" /> Salir</button>
          </div>
        </aside>
        <div class="content"><router-outlet /></div>
      </div>
    } @else {
      <router-outlet />
    }
  `,
})
export class App {
  auth = inject(AuthService);
  open = signal(false);

  constructor() {
    // close the drawer after navigating (small screens)
    inject(Router)
      .events.pipe(filter((e) => e instanceof NavigationEnd))
      .subscribe(() => this.open.set(false));
  }
}
