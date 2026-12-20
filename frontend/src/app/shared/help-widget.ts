import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { FAQS } from './help-content';
import { Icon } from './icon';
import { TourService } from './tour';
import { matches } from './ui';

/** Round "?" button in the corner that opens the frequent questions in a small floating window. */
@Component({
  selector: 'app-help-widget',
  imports: [FormsModule, Icon],
  host: { '(document:keydown.escape)': 'open.set(false)' },
  template: `
    @if (open()) {
      <section class="help-panel" role="dialog" aria-label="Preguntas frecuentes">
        <header>
          <h2>Preguntas frecuentes</h2>
          <button type="button" class="help-close" aria-label="Cerrar" (click)="open.set(false)">
            <app-icon name="close" />
          </button>
        </header>
        <input
          type="search"
          name="help-search"
          aria-label="Buscar en las preguntas"
          placeholder="Buscar…"
          [ngModel]="query()"
          (ngModelChange)="query.set($event)"
        />
        <div class="help-list">
          @for (f of items(); track f.question) {
            <details name="faq">
              <summary>{{ f.question }}</summary>
              <p>{{ f.answer }}</p>
            </details>
          } @empty {
            <p class="hint">No encontramos esa pregunta. Prueba con otra palabra.</p>
          }
        </div>
        <button type="button" class="secondary" data-tour-start (click)="replay()">Ver el tutorial</button>
      </section>
    }
    <button
      type="button"
      class="help-fab"
      [attr.aria-expanded]="open()"
      aria-label="Preguntas frecuentes"
      title="Preguntas frecuentes"
      (click)="open.set(!open())"
    >
      ?
    </button>
  `,
})
export class HelpWidget {
  private auth = inject(AuthService);
  private tour = inject(TourService);
  private router = inject(Router);
  open = signal(false);
  query = signal('');

  items = computed(() => {
    const role = this.auth.user()?.role;
    return FAQS.filter((f) => !f.roles || (role && f.roles.includes(role))).filter((f) =>
      matches(this.query(), f.question, f.answer),
    );
  });

  replay() {
    this.open.set(false);
    // inside a report, repeat the explanation of the report
    this.tour.start(this.router.url.startsWith('/reports/') ? 'report' : 'main');
  }
}
