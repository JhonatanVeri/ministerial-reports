import { only, showProblems } from '../../shared/form-check';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ACCESS_LABEL, AccessRequest, Church } from '../../core/models';
import { PendingService } from '../../core/pending';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, pageOf } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';
import { capitalize, dayName, monthName } from '../../shared/dates';

@Component({
  selector: 'app-access-requests',
  imports: [Loading, FormsModule, Icon, PageHeader, Pager],
  template: `
    <app-page-header icon="lock" heading="Acceso a reportes anteriores" />
    @if (load$.ready()) {
      @if (!isZonal()) {
        <p class="hint">
          Como pastor nuevo solo ves el directorio y los rubros. Para ver un reporte anterior, pide autorización al
          pastor zonal.
        </p>
        <section class="card">
          <p class="hint">Iglesia y mes <b class="req" aria-hidden="true">*</b></p>
          <div class="row">
            <select required name="church" [(ngModel)]="churchId">
              @for (c of churches(); track c.id) {
                <option [value]="c.id">{{ c.name }}</option>
              }
            </select>
            <input required type="month" name="month" [(ngModel)]="month" />
            <button data-tour="request-access" type="button" (click)="request()">Solicitar acceso</button>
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
          <option value="">Todas</option>
          <option value="pending">Pendientes</option>
          <option value="approved">Aprobadas</option>
          <option value="denied">Rechazadas</option>
        </select>
      </div>
      <table class="cards">
        <thead>
          <tr>
            <th>Iglesia</th>
            <th>Quién</th>
            <th>Mes</th>
            <th>Estado</th>
            <th>Solicitada</th>
            <th><span class="sr-only">Acciones</span></th>
          </tr>
        </thead>
        <tbody>
          @for (r of shown(); track r.id) {
            <tr>
              <td data-label="Iglesia">{{ churchName(r.church_id) }}</td>
              <td data-label="Quién">{{ r.requester_name }}</td>
              <td data-label="Mes">{{ capitalize(monthName(r.period)) }}</td>
              <td data-label="Estado">
                <span class="pill" [attr.data-s]="tone(r.status)">{{ label(r.status) }}</span>
              </td>
              <td data-label="Solicitada">{{ dayName(r.created_at) }}</td>
              <td>
                @if (isZonal() && r.status === 'pending') {
                  <button type="button" (click)="decide(r, true)"><app-icon name="check" /> Aprobar</button>
                  <button type="button" class="secondary" (click)="decide(r, false)">
                    <app-icon name="close" /> Rechazar
                  </button>
                }
              </td>
            </tr>
          } @empty {
            <tr>
              <td colspan="5">No hay solicitudes.</td>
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
export class AccessRequests {
  monthName = monthName;
  dayName = dayName;
  capitalize = capitalize;
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  load$ = new LoadState();
  private api = inject(ApiService);
  private auth = inject(AuthService);
  isZonal = computed(() => this.auth.user()?.role === 'zonal');
  churches = signal<Church[]>([]);
  requests = signal<AccessRequest[]>([]);
  private dialogs = inject(Dialogs);
  private pending = inject(PendingService);
  status = signal('');
  page = signal(1);
  found = computed(() => this.requests().filter((r) => !this.status() || r.status === this.status()));
  shown = computed(() => pageOf(this.found(), this.page()));
  tone = (s: string) => ({ pending: 'draft', approved: 'received', denied: 'returned' })[s] ?? 'draft';
  churchId = '';
  month = '';
  label = (s: string) => ACCESS_LABEL[s] ?? s;

  constructor() {
    this.api.churches().subscribe({
      next: (c) => {
        this.churches.set(c);
        this.churchId = c[0]?.id ?? '';
      },
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
    this.reload();
  }
  private reload() {
    this.api
      .accessRequests()
      .pipe(this.load$.track())
      .subscribe({ next: (r) => this.requests.set(r), error: () => undefined });
  }
  churchName(id: string) {
    return this.churches().find((c) => c.id === id)?.name ?? '';
  }

  request() {
    const problems = only({ church: !this.churchId && 'Elige la iglesia.', month: !this.month && 'Elige el mes.' });
    if (!showProblems(this.host.nativeElement, problems)) return;
    this.api.requestAccess(this.churchId, this.month + '-01').subscribe({
      next: () => {
        this.dialogs.success('Solicitud enviada.');
        this.reload();
      },
      error: () => this.dialogs.error('No se pudo enviar la solicitud.'),
    });
  }
  decide(r: AccessRequest, approve: boolean) {
    this.api.decideAccess(r.id, approve).subscribe({
      next: () => {
        this.dialogs.success(approve ? 'Acceso aprobado.' : 'Acceso rechazado.');
        this.reload();
        this.pending.refresh();
      },
      error: () => this.dialogs.error('No se pudo registrar la decisión.'),
    });
  }
}
