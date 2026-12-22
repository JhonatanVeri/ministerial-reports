import { Injectable, computed, inject, signal } from '@angular/core';
import { ApiService } from './api.service';
import { AuthService } from './auth.service';
import { monthName } from '../shared/dates';

export interface PendingItem {
  kind: 'receive' | 'returned' | 'access' | 'locked';
  text: string;
  link: string[];
  query?: Record<string, string>;
}

/** What is waiting for the signed-in user, built from the lists each role can already read. */
@Injectable({ providedIn: 'root' })
export class PendingService {
  private api = inject(ApiService);
  private auth = inject(AuthService);
  private found = signal<Record<string, PendingItem[]>>({});

  readonly items = computed(() => Object.values(this.found()).flat());

  count(kind: PendingItem['kind']) {
    return this.items().filter((i) => i.kind === kind).length;
  }

  refresh() {
    const user = this.auth.user();
    if (!user?.data_notice_accepted_at) {
      this.found.set({});
      return;
    }
    const put = (key: string, items: PendingItem[]) => this.found.update((f) => ({ ...f, [key]: items }));
    const ignore = () => undefined;

    if (user.role === 'admin') {
      this.api.accounts().subscribe({
        next: (list) =>
          put(
            'locked',
            list
              .filter((a) => a.is_locked)
              .map((a) => ({ kind: 'locked', text: `Cuenta bloqueada: ${a.full_name}`, link: ['/admin'] })),
          ),
        error: ignore,
      });
      return;
    }

    this.api.reports().subscribe({
      next: (list) => {
        const wanted = user.role === 'zonal' ? 'submitted' : 'returned';
        put(
          'reports',
          list
            .filter((r) => r.status === wanted && r.id)
            .map((r) =>
              user.role === 'zonal'
                ? {
                    kind: 'receive' as const,
                    text: `Por recibir: ${r.church_name} (${monthName(r.period)})`,
                    link: ['/zone'],
                    query: { month: r.period.slice(0, 7) },
                  }
                : {
                    kind: 'returned' as const,
                    text: `Devuelto: ${r.church_name} (${monthName(r.period)})`,
                    link: ['/reports', r.id!],
                  },
            ),
        );
      },
      error: ignore,
    });

    if (user.role === 'zonal') {
      this.api.accessRequests().subscribe({
        next: (list) =>
          put(
            'access',
            list
              .filter((r) => r.status === 'pending')
              .map((r) => ({
                kind: 'access' as const,
                text: `Solicitud de acceso al informe de ${monthName(r.period)}`,
                link: ['/access'],
              })),
          ),
        error: ignore,
      });
    }
  }
}
