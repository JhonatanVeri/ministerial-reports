import { Component, computed, input, model } from '@angular/core';
import { STATUS_LABEL } from '../core/models';
import { Icon } from './icon';

/** Same heading on every screen: icon, title, short line and the main actions on the right. */
@Component({
  selector: 'app-page-header',
  imports: [Icon],
  template: `
    <header class="page-head">
      <span class="page-icon"><app-icon [name]="icon()" /></span>
      <div class="page-title">
        <h1>{{ heading() }}</h1>
        @if (subtitle()) {
          <p>{{ subtitle() }}</p>
        }
      </div>
      <div class="page-actions"><ng-content /></div>
    </header>
  `,
})
export class PageHeader {
  icon = input.required<string>();
  heading = input.required<string>();
  subtitle = input('');
}

const STATUS_ICON: Record<string, string> = {
  draft: 'edit',
  submitted: 'send',
  received: 'check',
  returned: 'alert',
  missing: 'clock',
};

@Component({
  selector: 'app-status',
  imports: [Icon],
  template: `<span class="pill" [attr.data-s]="status()"><app-icon [name]="icon()" /> {{ label() }}</span>`,
})
export class StatusPill {
  status = input.required<string>();
  icon = computed(() => STATUS_ICON[this.status()] ?? 'info');
  label = computed(() => STATUS_LABEL[this.status()] ?? this.status());
}

export const PAGE_SIZE = 10;

/** The rows of the requested page; a page past the end (after filtering) falls back to the last one. */
export function pageOf<T>(rows: T[], page: number): T[] {
  const last = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const start = (Math.min(page, last) - 1) * PAGE_SIZE;
  return rows.slice(start, start + PAGE_SIZE);
}

@Component({
  selector: 'app-pager',
  imports: [Icon],
  template: `
    @if (pages() > 1) {
      <nav class="pager" aria-label="Páginas">
        <span>{{ total() }} resultados</span>
        <button type="button" class="secondary" aria-label="Anterior" [disabled]="current() <= 1" (click)="go(-1)">
          <app-icon name="left" />
        </button>
        <span>Página {{ current() }} de {{ pages() }}</span>
        <button
          type="button"
          class="secondary"
          aria-label="Siguiente"
          [disabled]="current() >= pages()"
          (click)="go(1)"
        >
          <app-icon name="right" />
        </button>
      </nav>
    }
  `,
})
export class Pager {
  total = input.required<number>();
  page = model(1);
  pages = computed(() => Math.max(1, Math.ceil(this.total() / PAGE_SIZE)));
  current = computed(() => Math.min(this.page(), this.pages()));
  go(step: number) {
    this.page.set(this.current() + step);
  }
}

/** Case and accent insensitive "does any of these contain the query". */
export function matches(query: string, ...values: (string | null | undefined)[]): boolean {
  const plain = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const q = plain(query.trim());
  return !q || values.some((v) => plain(v ?? '').includes(q));
}
