import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { Consolidated, ReportListItem, STATUS_LABEL, Zone, money } from '../../core/models';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../environments/environment';

@Component({
  selector: 'app-overview',
  imports: [FormsModule, RouterLink],
  template: `
    <h1>Zona: {{ zone()?.name }}</h1>
    <label>Mes <input type="month" name="month" [ngModel]="month()" (ngModelChange)="change($event)" /></label>
    <table>
      <thead><tr><th>Iglesia</th><th>Pastor</th><th>Estado</th><th>Retraso</th><th></th></tr></thead>
      <tbody>
        @for (r of items(); track r.church_id) {
          <tr [class.missing]="r.status === 'missing'">
            <td>{{ r.church_name }}</td>
            <td>{{ r.pastor_name }}</td>
            <td>{{ label(r.status) }} @if (r.pending_update) { <em>(actualización pendiente)</em> }</td>
            <td>{{ r.late_days > 0 ? r.late_days + ' días' : '' }}</td>
            <td>@if (r.id) { <a [routerLink]="['/reports', r.id]">Abrir</a> }</td>
          </tr>
        }
      </tbody>
    </table>
    @if (consolidated(); as c) {
      <section class="card">
        <h2>Consolidado de la zona (reportes recibidos)</h2>
        <dl>
          <dt>Reportes recibidos</dt><dd>{{ c.counts['received'] }} de {{ c.counts['total'] }}</dd>
          <dt>Diezmos</dt><dd>{{ m(c.totals['tithes']) }}</dd>
          <dt>Ofrendas</dt><dd>{{ m(c.totals['offerings']) }}</dd>
          <dt>Total entradas</dt><dd>{{ m(c.totals['total_entries']) }}</dd>
          <dt>Porcentaje Distrito</dt><dd>{{ m(c.totals['district']) }}</dd>
          <dt>Fondo E. Finca</dt><dd>{{ m(c.totals['finca']) }}</dd>
          <dt><strong>Total a enviar</strong></dt><dd><strong>{{ m(c.totals['total_to_send']) }}</strong></dd>
          <dt>Bautizados en agua</dt><dd>{{ c.totals['baptized_water'] }}</dd>
          <dt>Convertidos</dt><dd>{{ c.totals['converts'] }}</dd>
        </dl>
        <p class="hint">Solo suma los reportes que ya marcaste como recibidos, con su última versión enviada.</p>
      </section>
    }
    <p>Recibidos: {{ count('received') }} · Enviados por revisar: {{ count('submitted') }} · Sin reporte: {{ count('missing') }}</p>
  `,
})
export class Overview {
  private api = inject(ApiService);
  zone = signal<Zone | null>(null);
  items = signal<ReportListItem[]>([]);
  month = signal(this.defaultMonth());
  consolidated = signal<Consolidated | null>(null);
  m = money;
  label = (s: string) => STATUS_LABEL[s] ?? s;

  constructor() {
    inject(HttpClient).get<Zone[]>(`${environment.apiUrl}/zones`).subscribe((zones) => {
      this.zone.set(zones[0] ?? null);
      this.refresh();
    });
  }
  private defaultMonth() {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth() - 1, 1).toISOString().slice(0, 7);
  }
  change(value: string) { this.month.set(value); this.refresh(); }
  private refresh() {
    const z = this.zone();
    if (!z) return;
    const period = this.month() + '-01';
    this.api.overview(z.id, period).subscribe((r) => this.items.set(r));
    this.api.consolidated(z.id, period).subscribe((c) => this.consolidated.set(c));
  }
  count(status: string) { return this.items().filter((i) => i.status === status).length; }
}
