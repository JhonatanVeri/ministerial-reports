import { DatePipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { ActivityEntry } from '../../core/models';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, matches, pageOf } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';

@Component({
  selector: 'app-activity',
  imports: [Loading, FormsModule, DatePipe, Icon, PageHeader, Pager],
  template: `
    <app-page-header icon="history" heading="Registro de actividad" subtitle="Quién hizo qué, y cuándo">
      <button type="button" class="secondary" (click)="download()"><app-icon name="file" /> Descargar Excel</button>
    </app-page-header>
    @if (load$.ready()) {
      @if (entries().length >= 500) {
        <p class="hint">Se muestran las últimas 500 acciones.</p>
      }
      <div class="toolbar">
        <input
          type="search"
          name="activity-search"
          aria-label="Buscar en la actividad"
          placeholder="Buscar por persona, iglesia o correo"
          [ngModel]="query()"
          (ngModelChange)="query.set($event); page.set(1)"
        />
        <select
          name="action"
          aria-label="Filtrar por acción"
          [ngModel]="action()"
          (ngModelChange)="action.set($event); page.set(1)"
        >
          <option value="">Todas las acciones</option>
          @for (a of actions(); track a[0]) {
            <option [value]="a[0]">{{ a[1] }}</option>
          }
        </select>
      </div>
      <table class="cards">
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Quién</th>
            <th>Qué hizo</th>
            <th>Sobre</th>
          </tr>
        </thead>
        <tbody>
          @for (e of shown(); track $index) {
            <tr>
              <td data-label="Fecha">{{ e.at | date: 'dd/MM/yyyy h:mm a' }}</td>
              <td data-label="Quién">{{ e.actor }}</td>
              <td data-label="Qué hizo">{{ e.label }}</td>
              <td data-label="Sobre">{{ e.target }}</td>
            </tr>
          } @empty {
            <tr>
              <td colspan="4">Aún no hay actividad registrada.</td>
            </tr>
          }
        </tbody>
      </table>
      <app-pager [total]="found().length" [(page)]="page" />
    } @else {
      <app-loading [state]="load$" />
    }
  `,
})
export class Activity {
  load$ = new LoadState();
  private api = inject(ApiService);
  private dialogs = inject(Dialogs);
  entries = signal<ActivityEntry[]>([]);
  query = signal('');
  action = signal('');
  page = signal(1);
  actions = computed(() => [...new Map(this.entries().map((e) => [e.action, e.label]))]);
  found = computed(() =>
    this.entries().filter(
      (e) => (!this.action() || e.action === this.action()) && matches(this.query(), e.actor, e.target),
    ),
  );
  shown = computed(() => pageOf(this.found(), this.page()));

  constructor() {
    this.api
      .activity()
      .pipe(this.load$.track())
      .subscribe({
        next: (list) => this.entries.set(list),
        error: () => undefined,
      });
  }

  download() {
    this.api.exportActivity().subscribe({
      next: (blob) => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'actividad.xlsx';
        a.click();
        URL.revokeObjectURL(a.href);
      },
      error: () => this.dialogs.error('No se pudo descargar el archivo.'),
    });
  }
}
