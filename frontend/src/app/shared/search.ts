import { Component, ElementRef, HostListener, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { NavigationEnd, Router, RouterLink } from '@angular/router';
import { filter } from 'rxjs';
import { ApiService } from '../core/api.service';
import { AuthService } from '../core/auth.service';
import { STATUS_LABEL } from '../core/models';
import { Icon } from './icon';
import { matches } from './ui';

interface Hit {
  group: string;
  text: string;
  words: string;
  link: string[];
  query?: Record<string, string>;
}

/** Finds churches, people and reports among what the signed-in user can already list. */
import { monthName } from './dates';

@Component({
  selector: 'app-search',
  imports: [FormsModule, RouterLink, Icon],
  template: `
    <div class="search" [class.open]="open()">
      <button type="button" class="search-toggle" aria-label="Buscar" (click)="open.set(!open())">
        <app-icon name="search" />
      </button>
      <div class="search-box">
        <app-icon name="search" />
        <input
          type="search"
          name="global-search"
          autocomplete="off"
          aria-label="Buscar en la aplicación"
          placeholder="Buscar iglesia, pastor o informe"
          [ngModel]="query()"
          (ngModelChange)="query.set($event)"
          (focus)="load()"
          (keydown.escape)="query.set('')"
        />
        @if (query().trim().length >= 2) {
          <div class="drop">
            @for (h of hits(); track $index) {
              <a [routerLink]="h.link" [queryParams]="h.query">
                <small>{{ h.group }}</small> {{ h.text }}
              </a>
            } @empty {
              <p class="hint">Sin resultados.</p>
            }
          </div>
        }
      </div>
    </div>
  `,
})
export class GlobalSearch {
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  query = signal('');
  open = signal(false);
  private sources = signal<Record<string, Hit[]>>({});
  private loadedFor = '';

  hits = computed(() =>
    Object.values(this.sources())
      .flat()
      .filter((h) => matches(this.query(), h.words))
      .slice(0, 8),
  );

  constructor() {
    inject(Router)
      .events.pipe(filter((e) => e instanceof NavigationEnd))
      .subscribe(() => {
        this.query.set('');
        this.open.set(false);
        this.loadedFor = ''; // lists may have changed; read them again next time
      });
  }

  @HostListener('document:click', ['$event.target'])
  closeOutside(target: EventTarget | null) {
    if (!this.host.nativeElement.contains(target as Node)) this.query.set('');
  }

  load() {
    const user = this.auth.user();
    if (!user || this.loadedFor === user.id) return;
    this.loadedFor = user.id;
    this.sources.set({});
    const put = (key: string, hits: Hit[]) => this.sources.update((s) => ({ ...s, [key]: hits }));
    const ignore = () => undefined;

    this.api.churches().subscribe({
      next: (list) =>
        put(
          'churches',
          list.map((c) => ({
            group: 'Iglesia',
            text: c.name,
            words: c.name,
            link: user.role === 'pastor' ? ['/directory'] : ['/admin'],
          })),
        ),
      error: ignore,
    });

    if (user.role === 'admin') {
      this.api.accounts().subscribe({
        next: (list) =>
          put(
            'people',
            list.map((a) => ({
              group: 'Cuenta',
              text: `${a.full_name} · ${a.email}`,
              words: `${a.full_name} ${a.email}`,
              link: ['/admin'],
              query: { tab: 'accounts', q: a.email },
            })),
          ),
        error: ignore,
      });
      return;
    }

    if (user.role === 'zonal') {
      this.api.zones().subscribe({
        next: (zones) => {
          if (!zones[0]) return;
          this.api.zonePastors(zones[0].id).subscribe({
            next: (list) =>
              put(
                'people',
                list.map((p) => ({
                  group: 'Pastor',
                  text: `${p.full_name} · ${p.church_name}`,
                  words: `${p.full_name} ${p.email} ${p.church_name}`,
                  link: ['/admin'],
                  query: { tab: 'pastors', q: p.email },
                })),
              ),
            error: ignore,
          });
        },
        error: ignore,
      });
    }

    this.api.reports().subscribe({
      next: (list) =>
        put(
          'reports',
          list
            .filter((r) => r.id)
            .map((r) => {
              const month = r.period.slice(0, 7);
              // a sent report opens only after the zonal pastor marks it as received
              const waiting = user.role === 'zonal' && r.status === 'submitted';
              return {
                group: 'Informe',
                text: `${r.church_name} · ${monthName(r.period)} · ${STATUS_LABEL[r.status]}`,
                words: `${r.church_name} ${r.pastor_name ?? ''} ${month} ${monthName(r.period)}`,
                link: waiting ? ['/zone'] : ['/reports', r.id!],
                query: waiting ? { month } : undefined,
              };
            }),
        ),
      error: ignore,
    });
  }
}
