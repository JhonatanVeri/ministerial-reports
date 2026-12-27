import { Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { catchError, from, map, tap, throwError } from 'rxjs';
import { OfflineCache } from '../../core/offline-cache';
import { localDb } from '../../core/local-db';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Church, Report, ReportListItem, STATUS_LABEL } from '../../core/models';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, StatusPill, pageOf } from '../../shared/ui';

function previousMonth(): string {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth() - 1, 1).toISOString().slice(0, 7) + '-01';
}
import { LoadState, Loading } from '../../shared/loading';
import { capitalize, dayName, monthName } from '../../shared/dates';

@Component({
  selector: 'app-report-list',
  imports: [Loading, FormsModule, RouterLink, Icon, PageHeader, Pager, StatusPill],
  template: `
    <app-page-header
      icon="calendar"
      heading="Mis informes"
      [subtitle]="load$.ready() ? (reports().length === 1 ? '1 informe' : reports().length + ' informes') : ''"
    />
    @if (load$.ready()) {
      @if (offlineSince(); as when) {
        <p class="obs" role="note">
          Sin conexión: ves la lista guardada en este dispositivo ({{ when }}). Puedes abrir tus informes y seguir
          escribiendo.
        </p>
      }
      <label class="inline-field"
        >Mes del informe <input data-tour="month" type="month" name="month" [(ngModel)]="month"
      /></label>
      @for (church of churches(); track church.id) {
        <section class="card">
          <h2>{{ church.name }}</h2>
          @if (todo(church); as t) {
            <div class="todo" [class.todo-ok]="t.ok" role="status">
              <strong>{{ t.title }}</strong>
              @if (t.items.length) {
                <ul>
                  @for (i of t.items; track i) {
                    <li>{{ i }}</li>
                  }
                </ul>
              }
              @if (t.link) {
                <a class="action" [routerLink]="['/reports', t.link]"><app-icon name="eye" /> Abrir el informe</a>
              }
            </div>
          }
          <div data-tour="new-report">
            @if (existing(church); as e) {
              <p class="hint">El informe de {{ monthName(month) }} ya está creado. Para hacer otro, cambia el mes.</p>
              @if (isZonal() && e.id) {
                <a class="action" [routerLink]="['/reports', e.id]"><app-icon name="eye" /> Abrir el informe</a>
              }
            } @else {
              <button (click)="create(church, false)">
                <app-icon name="plus" /> Nuevo informe ({{ monthName(month) }})
              </button>
              @if (hasPrevious(church)) {
                <button class="secondary" (click)="create(church, true)">
                  <app-icon name="file" /> Nuevo copiando el anterior
                </button>
              }
            }
          </div>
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
            <th><span class="sr-only">Acciones</span></th>
          </tr>
        </thead>
        <tbody>
          @for (r of shown(); track r.id) {
            <tr>
              <td data-label="Iglesia" [style.view-transition-name]="opened() === r.id ? 'report-title' : null">
                {{ r.church_name }}
              </td>
              <td data-label="Mes">{{ capitalize(monthName(r.period)) }}</td>
              <td data-label="Estado">
                <app-status [status]="r.status" />
                @if (r.id && unsent().has(r.id)) {
                  <span class="late">(cambios sin subir)</span>
                }
                @if (r.late_days > 0) {
                  <span class="late">({{ r.late_days }} días de retraso)</span>
                }
              </td>
              <td data-label="Vence">{{ r.due_date ? dayName(r.due_date) : '' }}</td>
              <td>
                <a class="action" [routerLink]="['/reports', r.id]" (click)="opened.set(r.id)"
                  ><app-icon name="eye" /> Abrir</a
                >
                @if (r.id && r.status === 'draft' && !r.submitted_at && !isZonal()) {
                  <button type="button" class="danger" (click)="remove(r)">Eliminar</button>
                }
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="5">Aún no hay informes.</td>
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
  monthName = monthName;
  dayName = dayName;
  capitalize = capitalize;
  private api = inject(ApiService);
  private router = inject(Router);
  private cache = inject(OfflineCache);
  /** Set when the list on screen is the copy kept on this device. */
  offlineSince = signal<string | null>(null);
  user = inject(AuthService).user;
  month = previousMonth().slice(0, 7);
  get period() {
    return this.month + '-01';
  }
  churches = signal<Church[]>([]);
  reports = signal<ReportListItem[]>([]);
  private dialogs = inject(Dialogs);
  /** The row being opened shares its name with the report heading, so the title glides between pages. */
  opened = signal<string | null>(null);
  status = signal('');
  unsent = signal<Set<string>>(new Set());
  statusOptions = Object.entries(STATUS_LABEL).filter(([key]) => key !== 'missing');
  page = signal(1);
  found = computed(() => this.reports().filter((r) => !this.status() || r.status === this.status()));
  shown = computed(() => pageOf(this.found(), this.page()));

  constructor() {
    void localDb.entries('drafts').then((all) => this.unsent.set(new Set(all.map(([id]) => id))));
    this.api.churches().subscribe({
      next: (c) => this.churches.set(c),
      // offline is already said by the bar and the saved list: a dialog would cover it
      error: (e) => {
        if (e.status !== 0) this.dialogs.error('No se pudo completar. Revisa tu conexión.');
      },
    });
    this.api
      .reports()
      .pipe(
        tap((list) => this.cache.put('report-list:' + this.user()?.id, list)),
        // no connection: the list last seen on this device, so a draft can still be opened
        catchError((e) =>
          e.status === 0
            ? from(this.cache.get<ReportListItem[]>('report-list:' + this.user()?.id)).pipe(
                map((kept) => {
                  if (!kept) throw e;
                  this.offlineSince.set(new Date(kept.savedAt).toLocaleString('es-CO'));
                  return kept.value;
                }),
              )
            : throwError(() => e),
        ),
        this.load$.track(),
      )
      .subscribe({ next: (r) => this.reports.set(r), error: () => undefined });
  }

  /** Full detail of the drafts being worked on, to tell the pastor what is still missing. */
  private details = signal<Record<string, Report>>({});
  private asked = new Set<string>();
  private watcher = effect(() => {
    if (this.user()?.role !== 'pastor') return;
    for (const r of this.reports()) {
      if (!r.id || (r.status !== 'draft' && r.status !== 'returned') || this.asked.has(r.id)) continue;
      const id = r.id;
      this.asked.add(id);
      this.api.report(id).subscribe({
        next: (full) => untracked(() => this.details.update((d) => ({ ...d, [id]: full }))),
        error: () => undefined,
      });
    }
  });

  /** What the pastor still has to do for the chosen month (null when not a pastor or still loading). */
  todo(church: Church): { title: string; items: string[]; ok: boolean; link: string | null } | null {
    if (this.user()?.role !== 'pastor') return null;
    const period = this.period;
    const r = this.reports().find((x) => x.church_id === church.id && x.period === period && x.id);
    const due = r?.due_date ?? null;
    const dueText = due ? ` Vence el ${dayName(due)}.` : '';
    if (!r) {
      return {
        title: `Falta crear el informe de ${monthName(period)}.${dueText}`,
        items: [
          this.hasPrevious(church)
            ? 'Pulsa «Nuevo informe» (o «Nuevo copiando el anterior» para ahorrar digitación).'
            : 'Pulsa «Nuevo informe».',
        ],
        ok: false,
        link: null,
      };
    }
    if (r.status === 'submitted') {
      return {
        title: `Enviado: ${monthName(period)} espera la revisión del pastor zonal.`,
        items: [],
        ok: true,
        link: r.id,
      };
    }
    if (r.status === 'received') {
      return { title: `Recibido: ${monthName(period)} está completo. ¡Gracias!`, items: [], ok: true, link: r.id };
    }
    const items: string[] = [];
    if (r.status === 'returned') items.push('El pastor zonal dejó observaciones: corrígelas y vuelve a enviar.');
    const full = r.id ? this.details()[r.id] : undefined;
    if (full) {
      if (!full.document.services.length) items.push('Registra al menos un culto.');
      if (full.document.services.length && !full.summary.tithes_match)
        items.push('Los diezmos de los cultos no coinciden con la suma de los donantes.');
      if (full.document.services.length && !full.summary.offerings_match)
        items.push('Las ofrendas de los cultos no coinciden con «Ofrendas varias».');
    }
    items.push('Cuando todo esté listo, pulsa «Enviar al pastor zonal».');
    return { title: `Falta entregar el informe de ${monthName(period)}.${dueText}`, items, ok: false, link: r.id };
  }

  isZonal = computed(() => this.user()?.role !== 'pastor');
  /** Copying only takes data from the month right before, so it is offered only when that report exists. */
  hasPrevious(church: Church): boolean {
    const [year, month] = this.month.split('-').map(Number);
    const before = `${month === 1 ? year - 1 : year}-${String(month === 1 ? 12 : month - 1).padStart(2, '0')}-01`;
    return this.reports().some((x) => x.church_id === church.id && x.period === before && x.status !== 'missing');
  }
  /** The report of the chosen month, if the church already has one. */
  existing(church: Church): ReportListItem | undefined {
    return this.reports().find((x) => x.church_id === church.id && x.period === this.period && x.status !== 'missing');
  }
  async remove(r: ReportListItem) {
    if (!r.id) return;
    const id = r.id;
    const yes = await this.dialogs.confirm({
      title: 'Eliminar informe',
      message: `Se borrará el borrador de ${r.church_name} (${monthName(r.period)}) con sus comprobantes. Solo se pueden eliminar informes que nunca se enviaron. Esto no se puede deshacer.`,
      confirmLabel: 'Eliminar',
      danger: true,
    });
    if (!yes) return;
    this.api.deleteReport(id).subscribe({
      next: () => {
        this.reports.update((list) => list.filter((x) => x.id !== id));
        this.dialogs.success('Informe eliminado.');
      },
      error: (e) =>
        this.dialogs.error(
          typeof e.error?.detail === 'string'
            ? 'Solo se puede eliminar un informe sin enviar.'
            : 'No se pudo eliminar el informe.',
        ),
    });
  }

  create(church: Church, copy: boolean) {
    this.api.createReport(church.id, this.period, copy).subscribe({
      next: (r) => this.router.navigate(['/reports', r.id]),
      error: (e) => {
        const existing = this.reports().find((x) => x.church_id === church.id && x.period === this.period);
        if (e.status === 409 && existing?.id) this.router.navigate(['/reports', existing.id]);
        else this.dialogs.error(typeof e.error?.detail === 'string' ? e.error.detail : 'No se pudo crear el informe.');
      },
    });
  }
}
