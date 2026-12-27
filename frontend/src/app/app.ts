import { Component, ElementRef, HostListener, computed, effect, inject, signal, untracked } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { AuthService } from './core/auth.service';
import { PendingService } from './core/pending';
import { Online } from './core/online';
import { DialogHost } from './shared/dialogs';
import { Icon } from './shared/icon';
import { GlobalSearch } from './shared/search';
import { Tour } from './shared/tour';
import { HelpWidget } from './shared/help-widget';

const ROLE_LABEL: Record<string, string> = { admin: 'Administrador', zonal: 'Pastor zonal', pastor: 'Pastor' };

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Icon, DialogHost, GlobalSearch, Tour, HelpWidget],
  template: `
    @if (auth.user(); as u) {
      <div class="shell" [class.collapsed]="collapsed()">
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
              <p class="group">General</p>
              <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }" title="Informes">
                <app-icon name="calendar" /> <span class="label">Informes</span>
                @if (pending.count('returned'); as n) {
                  <span class="count">{{ n }}</span>
                }
              </a>
              <a routerLink="/historical" routerLinkActive="active" title="Meses anteriores">
                <app-icon name="history" /> <span class="label">Meses anteriores</span>
              </a>
              <a routerLink="/access" routerLinkActive="active" title="Accesos">
                <app-icon name="lock" /> <span class="label">Accesos</span>
                @if (pending.count('access'); as n) {
                  <span class="count">{{ n }}</span>
                }
              </a>
              <a routerLink="/directory" routerLinkActive="active" title="Directorio">
                <app-icon name="users" /> <span class="label">Directorio</span>
              </a>
            }
            @if (u.role === 'zonal') {
              <p class="group">Mi zona</p>
              <a
                routerLink="/zone"
                routerLinkActive="active"
                [routerLinkActiveOptions]="{ exact: true }"
                title="Mi zona"
              >
                <app-icon name="user" /> <span class="label">Mi zona</span>
                @if (pending.count('receive'); as n) {
                  <span class="count">{{ n }}</span>
                }
              </a>
              <a routerLink="/zone/dashboard" routerLinkActive="active" title="Tablero">
                <app-icon name="chart" /> <span class="label">Tablero</span>
              </a>
              <a routerLink="/zone/parameters" routerLinkActive="active" title="Parámetros">
                <app-icon name="sliders" /> <span class="label">Parámetros</span>
              </a>
            }
            @if (u.role !== 'pastor') {
              <p class="group">Ajustes</p>
              <a routerLink="/admin" routerLinkActive="active" title="Administración">
                <app-icon name="settings" /> <span class="label">Administración</span>
                @if (pending.count('locked'); as n) {
                  <span class="count">{{ n }}</span>
                }
              </a>
              <a routerLink="/activity" routerLinkActive="active" title="Actividad">
                <app-icon name="history" /> <span class="label">Actividad</span>
              </a>
              <a routerLink="/security" routerLinkActive="active" title="Seguridad">
                <app-icon name="shield" /> <span class="label">Seguridad</span>
              </a>
            }
            @if (u.role === 'admin') {
              <a routerLink="/system" routerLinkActive="active" title="Estado del sistema">
                <app-icon name="pulse" /> <span class="label">Estado del sistema</span>
              </a>
            }
          </nav>
        </aside>
        <div class="main">
          <header class="bar">
            <button type="button" class="menu-btn" (click)="open.set(!open())" [attr.aria-expanded]="open()">
              <app-icon [name]="open() ? 'close' : 'menu'" />
              <span class="sr-only">Menú</span>
            </button>
            <strong class="bar-name">ICC Distrito Nororiente</strong>
            <app-search />
            <div class="pop">
              <button
                type="button"
                class="bar-btn"
                data-bell
                (click)="toggle('bell')"
                [attr.aria-expanded]="panel() === 'bell'"
              >
                <app-icon name="bell" />
                <span class="sr-only">Pendientes</span>
                @if (pending.items().length; as n) {
                  <span class="count">{{ n }}</span>
                }
              </button>
              @if (panel() === 'bell') {
                <div class="drop">
                  <p class="drop-title">Pendientes</p>
                  @for (i of pending.items(); track $index) {
                    <a [routerLink]="i.link" [queryParams]="i.query">{{ i.text }}</a>
                  } @empty {
                    <p class="hint">No tienes pendientes.</p>
                  }
                </div>
              }
            </div>
            <div class="pop">
              <button
                type="button"
                class="bar-btn user"
                data-user
                (click)="toggle('user')"
                [attr.aria-expanded]="panel() === 'user'"
              >
                <span class="avatar">{{ initial() }}</span>
                <span class="who">
                  <strong>{{ u.full_name }}</strong>
                  <small>{{ roleLabel() }}</small>
                </span>
              </button>
              @if (panel() === 'user') {
                <div class="drop">
                  <p class="drop-title">{{ u.email }}</p>
                  <a routerLink="/profile"><app-icon name="user" /> Mi perfil</a>
                  @if (u.role === 'admin') {
                    <a routerLink="/security"><app-icon name="shield" /> Seguridad</a>
                  }
                  <button type="button" class="secondary" (click)="auth.logout()">
                    <app-icon name="logout" /> Salir
                  </button>
                </div>
              }
            </div>
          </header>
          @if (!online.online()) {
            <p class="offline-bar" role="status">
              Sin conexión. Lo que escribas en los informes abiertos se guarda en este dispositivo; si cierras el
              informe, ábrelo al volver internet para enviarlo.
            </p>
          }
          <main class="content" id="contenido"><router-outlet /></main>
        </div>
        @if (u.role === 'pastor') {
          <nav class="tabbar" aria-label="Accesos rápidos">
            <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">
              <app-icon name="calendar" /> Informes
            </a>
            <a routerLink="/directory" routerLinkActive="active"><app-icon name="users" /> Directorio</a>
            <a routerLink="/historical" routerLinkActive="active"><app-icon name="history" /> Meses anteriores</a>
          </nav>
        }
      </div>
    } @else {
      <router-outlet />
    }
    @if (auth.user()?.data_notice_accepted_at) {
      <app-help-widget />
    }
    <app-tour />
    <app-dialog-host />
  `,
})
export class App {
  @HostListener('focusin', ['$event'])
  selectOnFocus(event: FocusEvent) {
    const field = event.target as HTMLInputElement;
    if (field.type === 'number') field.select();
  }

  auth = inject(AuthService);
  pending = inject(PendingService);
  online = inject(Online);
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  open = signal(false);
  panel = signal<'bell' | 'user' | null>(null);
  /** Desktop only: icons-only sidebar, remembered on this device. */
  collapsed = signal(localStorage.getItem('sidebar') === 'collapsed');
  initial = computed(() => this.auth.user()?.full_name.charAt(0).toUpperCase() ?? '');
  roleLabel = computed(() => ROLE_LABEL[this.auth.user()?.role ?? ''] ?? '');

  constructor() {
    // close the drawer and menus after navigating, and look again for pending work
    inject(Router)
      .events.pipe(filter((e) => e instanceof NavigationEnd))
      .subscribe(() => {
        this.open.set(false);
        this.panel.set(null);
        this.pending.refresh();
        // a table wider than the screen scrolls sideways: keyboard users must be able to reach it
        setTimeout(() => {
          document.querySelectorAll<HTMLElement>('main table').forEach((t) => {
            if (t.scrollWidth > t.clientWidth + 1) t.setAttribute('tabindex', '0');
          });
        }, 600);
      });
    effect(() => {
      this.auth.user();
      untracked(() => this.pending.refresh());
    });
  }

  toggle(which: 'bell' | 'user') {
    this.panel.update((p) => (p === which ? null : which));
    if (this.panel() === 'bell') this.pending.refresh();
  }

  @HostListener('document:click', ['$event.target'])
  closeOutside(target: EventTarget | null) {
    const inside = [...this.host.nativeElement.querySelectorAll('.pop')].some((p) => p.contains(target as Node));
    if (!inside) this.panel.set(null);
  }

  toggleSidebar() {
    this.collapsed.update((c) => !c);
    localStorage.setItem('sidebar', this.collapsed() ? 'collapsed' : 'open');
  }
}
