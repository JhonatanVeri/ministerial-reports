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
      <div class="shell" [class.collapsed]="collapsed()">
        <header class="topbar">
          <button type="button" class="icon-btn" (click)="open.set(!open())" [attr.aria-expanded]="open()">
            <app-icon [name]="open() ? 'close' : 'menu'" />
            <span class="sr-only">Menú</span>
          </button>
          <img src="logo.png" alt="" width="28" height="28" />
          <strong>ICC Distrito Nororiente</strong>
        </header>
        <aside class="side" [class.open]="open()">
          <button
            type="button"
            class="collapse"
            (click)="toggleSidebar()"
            [attr.aria-expanded]="!collapsed()"
            [attr.aria-label]="collapsed() ? 'Desplegar menú' : 'Plegar menú'"
            [title]="collapsed() ? 'Desplegar menú' : 'Plegar menú'"
          >
            <app-icon [name]="collapsed() ? 'right' : 'left'" />
          </button>
          <div class="brand">
            <img class="full" src="logo-row.png" alt="Logo de la Iglesia Cuadrangular" width="540" height="120" />
            <img class="mini" src="logo.png" alt="" width="256" height="256" />
            <strong>ICC<br />Distrito Nororiente</strong>
          </div>
          <nav aria-label="Principal">
            @if (u.role !== 'admin') {
              <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">
                <app-icon name="calendar" title="Reportes" /> <span class="label">Reportes</span>
              </a>
            }
            @if (u.role !== 'pastor') {
              <a routerLink="/admin" routerLinkActive="active">
                <app-icon name="settings" title="Administración" /> <span class="label">Administración</span>
              </a>
            }
            @if (u.role !== 'admin') {
              <a routerLink="/directory" routerLinkActive="active">
                <app-icon name="users" title="Directorio" /> <span class="label">Directorio</span>
              </a>
              <a routerLink="/access" routerLinkActive="active">
                <app-icon name="lock" title="Accesos" /> <span class="label">Accesos</span>
              </a>
              <a routerLink="/historical" routerLinkActive="active">
                <app-icon name="history" title="Meses anteriores" /> <span class="label">Meses anteriores</span>
              </a>
            }
            @if (u.role === 'zonal') {
              <a routerLink="/zone" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">
                <app-icon name="user" title="Mi zona" /> <span class="label">Mi zona</span>
              </a>
              <a routerLink="/zone/dashboard" routerLinkActive="active">
                <app-icon name="chart" title="Tablero" /> <span class="label">Tablero</span>
              </a>
              <a routerLink="/zone/parameters" routerLinkActive="active">
                <app-icon name="sliders" title="Parámetros" /> <span class="label">Parámetros</span>
              </a>
            }
            @if (u.role !== 'pastor') {
              <a routerLink="/security" routerLinkActive="active">
                <app-icon name="shield" title="Seguridad" /> <span class="label">Seguridad</span>
              </a>
            }
          </nav>
          <div class="who">
            <span class="name"
              ><app-icon name="users" [title]="u.full_name" /> <span class="label">{{ u.full_name }}</span></span
            >
            <button type="button" class="secondary" (click)="auth.logout()">
              <app-icon name="logout" title="Salir" /> <span class="label">Salir</span>
            </button>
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
  /** Desktop only: icons-only sidebar, remembered on this device. */
  collapsed = signal(localStorage.getItem('sidebar') === 'collapsed');

  toggleSidebar() {
    this.collapsed.update((c) => !c);
    localStorage.setItem('sidebar', this.collapsed() ? 'collapsed' : 'open');
  }

  constructor() {
    // close the drawer after navigating (small screens)
    inject(Router)
      .events.pipe(filter((e) => e instanceof NavigationEnd))
      .subscribe(() => this.open.set(false));
  }
}
