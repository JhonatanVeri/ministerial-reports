import { Subscription } from 'rxjs';
import { only, showProblems, tooShort } from '../../shared/form-check';
import { tap } from 'rxjs';
import { Component, ElementRef, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Icon } from '../../shared/icon';
import { ApiService } from '../../core/api.service';
import { Consolidated, ReportListItem, Zone, money } from '../../core/models';
import { PendingService } from '../../core/pending';
import { Dialogs, Modal } from '../../shared/dialogs';
import { PageHeader, StatusPill } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';

@Component({
  selector: 'app-overview',
  imports: [Loading, FormsModule, RouterLink, Icon, Modal, PageHeader, StatusPill],
  template: `
    <app-page-header
      icon="home"
      heading="Iglesia Cristiana Cuadrangular"
      [subtitle]="churchName() || zone()?.name || ''"
    />
    @if (load$.ready()) {
      <p class="hint">Un informe enviado se abre después de marcarlo como recibido.</p>
      <section class="card">
        <label
          ><span class="title-icon"><app-icon name="calendar" /> <strong>Mes</strong></span>
          <input type="month" name="month" [ngModel]="month()" (ngModelChange)="change($event)"
        /></label>
      </section>
      <table data-tour="overview" class="cards">
        <thead>
          <tr>
            <th>Iglesia</th>
            <th>Pastor</th>
            <th>Estado</th>
            <th>Retraso</th>
            <th><span class="sr-only">Acciones</span></th>
          </tr>
        </thead>
        <tbody>
          @for (r of items(); track r.church_id) {
            <tr [class.missing]="r.status === 'missing'">
              <td data-label="Iglesia">{{ r.church_name }}</td>
              <td data-label="Pastor">{{ r.pastor_name }}</td>
              <td data-label="Estado">
                <app-status [status]="r.status" />
                @if (r.pending_update) {
                  <em>(actualización pendiente)</em>
                }
              </td>
              <td data-label="Retraso">{{ r.late_days > 0 ? r.late_days + ' días' : '' }}</td>
              <td>
                @if (r.id && r.status === 'submitted') {
                  <button type="button" (click)="receive(r)"><app-icon name="check" /> Marcar como recibido</button>
                  <button type="button" class="secondary" (click)="startReturn(r)">
                    <app-icon name="history" /> Devolver
                  </button>
                } @else if (r.id && r.status !== 'returned') {
                  <a class="action" [routerLink]="['/reports', r.id]"><app-icon name="eye" /> Abrir</a>
                }
              </td>
            </tr>
          }
        </tbody>
      </table>
      @if (consolidated(); as c) {
        <section class="card">
          <h2 data-tour="consolidated" class="title-icon">
            <app-icon name="file" /> Consolidado de la zona (informes recibidos)
          </h2>
          <dl>
            <dt>Informes recibidos</dt>
            <dd>{{ c.counts['received'] }} de {{ c.counts['total'] }}</dd>
            <dt>Diezmos</dt>
            <dd>{{ m(c.totals['tithes']) }}</dd>
            <dt>Ofrendas</dt>
            <dd>{{ m(c.totals['offerings']) }}</dd>
            <dt>Total entradas</dt>
            <dd>{{ m(c.totals['total_entries']) }}</dd>
            <dt>Porcentaje Distrito</dt>
            <dd>{{ m(c.totals['district']) }}</dd>
            <dt>Fondo E. Finca</dt>
            <dd>{{ m(c.totals['finca']) }}</dd>
            <dt class="total">Total a enviar</dt>
            <dd class="total">{{ m(c.totals['total_to_send']) }}</dd>
            <dt>Bautizados en agua</dt>
            <dd>{{ c.totals['baptized_water'] }}</dd>
            <dt>Convertidos</dt>
            <dd>{{ c.totals['converts'] }}</dd>
          </dl>
          <p class="note">
            <app-icon name="info" /> Solo suma los informes que ya marcaste como recibidos, con su última versión
            enviada.
          </p>
        </section>
      }
      <p class="summary-line">
        <app-icon name="check" /> Recibidos: {{ count('received') }} · Enviados por revisar: {{ count('submitted') }} ·
        Sin informe:
        {{ count('missing') }}
      </p>
      @if (returning(); as r) {
        <app-modal [heading]="'Devolver a ' + r.church_name" (closed)="returning.set(null)">
          <label
            >Observaciones para el pastor
            <textarea name="observation" rows="4" [(ngModel)]="observation"></textarea>
          </label>
          <div class="modal-actions">
            <button type="button" class="secondary" (click)="returning.set(null)">Cancelar</button>
            <button type="button" (click)="sendReturn(r)">Enviar observaciones</button>
          </div>
        </app-modal>
      }
    } @else {
      <app-loading [state]="load$" />
    }
  `,
})
export class Overview {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  load$ = new LoadState();
  private api = inject(ApiService);
  zone = signal<Zone | null>(null);
  churchName = signal('');
  items = signal<ReportListItem[]>([]);
  month = signal(this.defaultMonth());
  consolidated = signal<Consolidated | null>(null);
  m = money;
  private dialogs = inject(Dialogs);
  private pending = inject(PendingService);
  returning = signal<ReportListItem | null>(null);
  observation = '';

  constructor() {
    // a pending notice links here with ?month=YYYY-MM
    inject(ActivatedRoute).queryParamMap.subscribe((q) => {
      const month = q.get('month');
      if (month) this.change(month);
    });
    this.api.myChurches().subscribe({
      next: (list) => this.churchName.set(list.map((c) => c.name).join(' · ')),
      error: () => undefined, // only the subtitle
    });
    inject(ApiService)
      .zones()
      .pipe(tap({ error: (e) => this.load$.failed.set(e.status) }))
      .subscribe((zones) => {
        this.zone.set(zones[0] ?? null);
        this.refresh();
        if (!zones[0]) this.load$.done();
      });
  }
  private defaultMonth() {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth() - 1, 1).toISOString().slice(0, 7);
  }
  async receive(r: ReportListItem) {
    const yes = await this.dialogs.confirm({
      title: 'Marcar como recibido',
      message: `El informe de ${r.church_name} sumará al consolidado y podrás abrirlo.`,
      confirmLabel: 'Marcar como recibido',
    });
    if (!yes) return;
    this.api.receive(r.id!).subscribe({
      next: () => {
        this.dialogs.success(`Informe de ${r.church_name} recibido.`);
        this.refresh();
        this.pending.refresh();
      },
      error: () => this.dialogs.error('No se pudo marcar como recibido.'),
    });
  }
  startReturn(r: ReportListItem) {
    this.returning.set(r);
    this.observation = '';
  }
  sendReturn(r: ReportListItem) {
    const problems = only({ observation: tooShort(this.observation, 3) && 'Escribe qué debe corregir.' });
    if (!showProblems(this.host.nativeElement, problems)) return;
    this.api.returnReport(r.id!, this.observation).subscribe({
      next: () => {
        this.returning.set(null);
        this.dialogs.success(`Devuelto a ${r.church_name} con observaciones.`);
        this.refresh();
        this.pending.refresh();
      },
      error: () => this.dialogs.error('No se pudo devolver el informe.'),
    });
  }
  change(value: string) {
    this.month.set(value);
    this.refresh();
  }
  private requests: Subscription[] = [];
  private refresh() {
    const z = this.zone();
    if (!z) return;
    const period = this.month() + '-01';
    this.requests.forEach((r) => r.unsubscribe());
    const overview = this.api
      .overview(z.id, period)
      .pipe(this.load$.track())
      .subscribe({ next: (r) => this.items.set(r), error: () => undefined });
    const totals = this.api.consolidated(z.id, period).subscribe({
      next: (c) => this.consolidated.set(c),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
    this.requests = [overview, totals];
  }
  count(status: string) {
    return this.items().filter((i) => i.status === status).length;
  }
}
