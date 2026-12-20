import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Church, ReportListItem, STATUS_LABEL } from '../../core/models';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, StatusPill, pageOf } from '../../shared/ui';

function previousMonth(): string {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth() - 1, 1).toISOString().slice(0, 7) + '-01';
}
import { LoadState, Loading } from '../../shared/loading';

@Component({
  selector: 'app-report-list',
  imports: [Loading, FormsModule, RouterLink, Icon, PageHeader, Pager, StatusPill],
  template: `
    <app-page-header
      icon="calendar"
      heading="Mis reportes"
      [subtitle]="load$.ready() ? (reports().length === 1 ? '1 informe' : reports().length + ' informes') : ''"
    />
    @if (load$.ready()) {
      <label>Mes del reporte <input data-tour="month" type="month" name="month" [(ngModel)]="month" /></label>
      @for (church of churches(); track church.id) {
        <section class="card">
          <h2>{{ church.name }}</h2>
          <button data-tour="new-report" (click)="create(church, false)">
            <app-icon name="plus" /> Nuevo reporte ({{ month }})
          </button>
          <button class="secondary" (click)="create(church, true)">
            <app-icon name="file" /> Nuevo copiando el anterior
          </button>
        </section>
      }
      <div class="toolbar">
        <select
          name="status"
          aria-label="Filtrar por estado"
          [ngModel]="status()"
          (ngModelChange)="status.set($event); page.set(1)"
        >
          <option value="">Todos los estados</option>
          @for (o of statusOptions; track o[0]) {
            <option [value]="o[0]">{{ o[1] }}</option>
          }
        </select>
      </div>
      <table data-tour="report-list" class="cards">
        <thead>
          <tr>
            <th>Iglesia</th>
            <th>Mes</th>
            <th>Estado</th>
            <th>Vence</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          @for (r of shown(); track r.id) {
            <tr>
              <td data-label="Iglesia">{{ r.church_name }}</td>
              <td data-label="Mes">{{ r.period.slice(0, 7) }}</td>
              <td data-label="Estado">
                <app-status [status]="r.status" />
                @if (r.late_days > 0) {
                  <span class="late">({{ r.late_days }} días de retraso)</span>
                }
              </td>
              <td data-label="Vence">{{ r.due_date }}</td>
              <td>
                <a class="action" [routerLink]="['/reports', r.id]"><app-icon name="eye" /> Abrir</a>
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="5">Aún no hay reportes.</td>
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
export class ReportList {
  load$ = new LoadState();
  private api = inject(ApiService);
  private router = inject(Router);
  user = inject(AuthService).user;
  month = previousMonth().slice(0, 7);
  get period() {
    return this.month + '-01';
  }
  churches = signal<Church[]>([]);
  reports = signal<ReportListItem[]>([]);
  private dialogs = inject(Dialogs);
  status = signal('');
  statusOptions = Object.entries(STATUS_LABEL).filter(([key]) => key !== 'missing');
  page = signal(1);
  found = computed(() => this.reports().filter((r) => !this.status() || r.status === this.status()));
  shown = computed(() => pageOf(this.found(), this.page()));

  constructor() {
    this.api.churches().subscribe((c) => this.churches.set(c));
    this.api
      .reports()
      .pipe(this.load$.track())
      .subscribe({ next: (r) => this.reports.set(r), error: () => undefined });
  }

  create(church: Church, copy: boolean) {
    this.api.createReport(church.id, this.period, copy).subscribe({
      next: (r) => this.router.navigate(['/reports', r.id]),
      error: (e) => {
        const existing = this.reports().find((x) => x.church_id === church.id && x.period === this.period);
        if (e.status === 409 && existing?.id) this.router.navigate(['/reports', existing.id]);
        else this.dialogs.error(typeof e.error?.detail === 'string' ? e.error.detail : 'No se pudo crear el reporte.');
      },
    });
  }
}
