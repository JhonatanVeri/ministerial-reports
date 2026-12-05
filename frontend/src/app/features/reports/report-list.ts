import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Church, ReportListItem, STATUS_LABEL } from '../../core/models';

function previousMonth(): string {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth() - 1, 1).toISOString().slice(0, 7) + '-01';
}

@Component({
  selector: 'app-report-list',
  imports: [FormsModule, RouterLink],
  template: `
    <h1>Mis reportes</h1>
    <label>Mes del reporte <input type="month" name="month" [(ngModel)]="month" /></label>
    @for (church of churches(); track church.id) {
      <section class="card">
        <h2>{{ church.name }}</h2>
        <button (click)="create(church, false)">Nuevo reporte ({{ month }})</button>
        <button class="secondary" (click)="create(church, true)">Nuevo copiando el anterior</button>
      </section>
    }
    @if (error()) {
      <p class="error" role="alert">{{ error() }}</p>
    }
    <table>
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
        @for (r of reports(); track r.id) {
          <tr>
            <td>{{ r.church_name }}</td>
            <td>{{ r.period.slice(0, 7) }}</td>
            <td>
              <span class="pill" [attr.data-s]="r.status">{{ label(r.status) }}</span>
              @if (r.late_days > 0) {
                <span class="late">({{ r.late_days }} días de retraso)</span>
              }
            </td>
            <td>{{ r.due_date }}</td>
            <td><a [routerLink]="['/reports', r.id]">Abrir</a></td>
          </tr>
        } @empty {
          <tr>
            <td colspan="5">Aún no hay reportes.</td>
          </tr>
        }
      </tbody>
    </table>
  `,
})
export class ReportList {
  private api = inject(ApiService);
  private router = inject(Router);
  user = inject(AuthService).user;
  month = previousMonth().slice(0, 7);
  get period() {
    return this.month + '-01';
  }
  churches = signal<Church[]>([]);
  reports = signal<ReportListItem[]>([]);
  error = signal('');
  label = (s: string) => STATUS_LABEL[s] ?? s;

  constructor() {
    this.api.churches().subscribe((c) => this.churches.set(c));
    this.api.reports().subscribe((r) => this.reports.set(r));
  }

  create(church: Church, copy: boolean) {
    this.error.set('');
    this.api.createReport(church.id, this.period, copy).subscribe({
      next: (r) => this.router.navigate(['/reports', r.id]),
      error: (e) => {
        const existing = this.reports().find((x) => x.church_id === church.id && x.period === this.period);
        if (e.status === 409 && existing?.id) this.router.navigate(['/reports', existing.id]);
        else this.error.set(typeof e.error?.detail === 'string' ? e.error.detail : 'No se pudo crear el reporte.');
      },
    });
  }
}
