import { Component, input, signal } from '@angular/core';
import { MonoTypeOperatorFunction, tap } from 'rxjs';
import { Icon } from './icon';

/** Whether the main data of a screen has arrived, or why it could not. */
export class LoadState {
  readonly ready = signal(false);
  /** HTTP status of the failure (0 = no connection); null while nothing failed. */
  readonly failed = signal<number | null>(null);

  track<T>(): MonoTypeOperatorFunction<T> {
    return tap<T>({
      next: () => this.done(),
      error: (e: { status?: number }) => this.failed.set(e.status ?? 0),
    });
  }
  done() {
    this.ready.set(true);
    this.failed.set(null);
  }
}

/** Grey silhouette of the screen while it loads; the reason and a retry button if it cannot. */
@Component({
  selector: 'app-loading',
  imports: [Icon],
  template: `
    @if (state().failed() === null) {
      <div class="skeleton" role="status" aria-label="Cargando">
        @if (kind() === 'form') {
          @for (card of [1, 2, 3]; track card) {
            <div class="sk-card">
              <i class="sk sk-title"></i>
              <div class="sk-grid">
                @for (field of [1, 2, 3, 4]; track field) {
                  <i class="sk sk-field"></i>
                }
              </div>
            </div>
          }
        } @else {
          <i class="sk sk-field"></i>
          <div class="sk-card">
            @for (row of [1, 2, 3, 4, 5]; track row) {
              <div class="sk-row"><i class="sk"></i><i class="sk"></i><i class="sk sk-short"></i></div>
            }
          </div>
        }
      </div>
    } @else {
      <section class="card state" role="alert">
        <span class="state-icon"><app-icon name="alert" /></span>
        <h2>{{ title() }}</h2>
        <p>{{ message() }}</p>
        <button type="button" (click)="retry()"><app-icon name="history" /> Intentar de nuevo</button>
      </section>
    }
  `,
})
export class Loading {
  state = input.required<LoadState>();
  kind = input<'table' | 'form'>('table');

  title() {
    const s = this.state().failed();
    if (s === 0) return 'Sin conexión';
    if (s === 403 || s === 404) return 'No disponible';
    return 'Algo salió mal';
  }
  message() {
    const s = this.state().failed();
    if (s === 0) return 'No se pudo hablar con el servidor. Revisa tu internet.';
    if (s === 403 || s === 404) return 'No existe o tu cuenta no tiene permiso para verlo.';
    return 'El servidor no pudo responder. Intenta de nuevo en un momento.';
  }
  retry() {
    location.reload();
  }
}
