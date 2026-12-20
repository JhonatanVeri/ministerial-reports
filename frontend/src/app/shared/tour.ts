import { Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { Router } from '@angular/router';
import { Injectable } from '@angular/core';
import { AuthService } from '../core/auth.service';
import { TOURS, TourStep } from './help-content';

/** Guided tour shown the first time each person signs in on a device; repeatable from Help. */
@Injectable({ providedIn: 'root' })
export class TourService {
  private auth = inject(AuthService);
  private router = inject(Router);
  private index = signal<number | null>(null);
  private marked: Element | null = null;

  readonly steps = computed(() => TOURS[this.auth.user()?.role ?? 'pastor']);
  readonly position = computed(() => this.index() ?? 0);
  readonly step = computed<TourStep | null>(() => {
    const i = this.index();
    return i === null ? null : (this.steps()[i] ?? null);
  });
  /** Who should see it now: signed in, data notice accepted. */
  private readonly reader = computed(() => {
    const user = this.auth.user();
    return user?.data_notice_accepted_at ? user.id : null;
  });

  constructor() {
    effect(() => {
      const reader = this.reader();
      untracked(() => {
        this.close();
        if (reader && !localStorage.getItem(this.key(reader))) this.index.set(0);
      });
    });
  }

  start() {
    this.go(0);
  }
  next() {
    if (this.position() + 1 < this.steps().length) this.go(this.position() + 1);
    else this.finish();
  }
  back() {
    this.go(Math.max(0, this.position() - 1));
  }
  /** Skipping and finishing both mean "do not show it again". */
  finish() {
    const user = this.auth.user();
    if (user) localStorage.setItem(this.key(user.id), '1');
    this.close();
  }

  private key(userId: string) {
    return `mr.tour.${userId}`;
  }
  private close() {
    this.index.set(null);
    this.mark(null);
  }
  private go(i: number) {
    this.index.set(i);
    const step = this.steps()[i];
    const arrive = () => this.mark(step.target ?? null);
    if (step.path) void this.router.navigateByUrl(step.path).then(arrive);
    else arrive();
  }
  private mark(selector: string | null) {
    this.marked?.classList.remove('tour-target');
    this.marked = selector ? document.querySelector(selector) : null;
    this.marked?.classList.add('tour-target');
  }
}

@Component({
  selector: 'app-tour',
  template: `
    @if (tour.step(); as s) {
      <aside class="tour" role="dialog" aria-labelledby="tour-title" aria-live="polite">
        <p class="hint">Paso {{ tour.position() + 1 }} de {{ tour.steps().length }}</p>
        <h2 id="tour-title">{{ s.title }}</h2>
        <p>{{ s.text }}</p>
        @if (s.how) {
          <ol>
            @for (line of s.how; track line) {
              <li>{{ line }}</li>
            }
          </ol>
        }
        <div class="tour-actions">
          <button type="button" class="secondary" data-tour-skip (click)="tour.finish()">Saltar tutorial</button>
          @if (tour.position() > 0) {
            <button type="button" class="secondary" (click)="tour.back()">Atrás</button>
          }
          <button type="button" data-tour-next (click)="tour.next()">
            {{ tour.position() + 1 === tour.steps().length ? 'Terminar' : 'Siguiente' }}
          </button>
        </div>
      </aside>
    }
  `,
})
export class Tour {
  tour = inject(TourService);
}
