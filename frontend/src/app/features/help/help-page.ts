import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../core/auth.service';
import { FAQS } from '../../shared/help-content';
import { Icon } from '../../shared/icon';
import { TourService } from '../../shared/tour';
import { PageHeader, matches } from '../../shared/ui';

@Component({
  selector: 'app-help-page',
  imports: [FormsModule, Icon, PageHeader],
  template: `
    <app-page-header icon="info" heading="Preguntas frecuentes">
      <button type="button" class="secondary" (click)="tour.start()"><app-icon name="info" /> Ver el tutorial</button>
    </app-page-header>
    <div class="toolbar">
      <input
        type="search"
        name="q"
        aria-label="Buscar en las preguntas"
        placeholder="Buscar…"
        [ngModel]="query()"
        (ngModelChange)="query.set($event)"
      />
    </div>
    @for (group of groups(); track group.topic) {
      <section class="card faq">
        <h2>{{ group.topic }}</h2>
        @for (f of group.items; track f.question) {
          <details>
            <summary>{{ f.question }}</summary>
            <p>{{ f.answer }}</p>
          </details>
        }
      </section>
    } @empty {
      <p class="hint">No encontramos esa pregunta. Prueba con otra palabra o consulta al pastor zonal.</p>
    }
  `,
})
export class HelpPage {
  private auth = inject(AuthService);
  tour = inject(TourService);
  query = signal('');

  groups = computed(() => {
    const role = this.auth.user()?.role;
    const visible = FAQS.filter((f) => !f.roles || (role && f.roles.includes(role))).filter((f) =>
      matches(this.query(), f.question, f.answer),
    );
    return [...new Set(visible.map((f) => f.topic))].map((topic) => ({
      topic,
      items: visible.filter((f) => f.topic === topic),
    }));
  });
}
