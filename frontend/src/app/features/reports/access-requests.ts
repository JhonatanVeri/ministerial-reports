import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { ACCESS_LABEL, AccessRequest, Church } from '../../core/models';

@Component({
  selector: 'app-access-requests',
  imports: [FormsModule],
  template: `
    <h1>Acceso a reportes anteriores</h1>
    @if (!isZonal()) {
      <p class="hint">
        Como pastor nuevo solo ves el directorio y los rubros. Para ver un reporte anterior, pide autorización al pastor
        zonal.
      </p>
      <section class="card">
        <div class="row">
          <select name="church" [(ngModel)]="churchId">
            @for (c of churches(); track c.id) {
              <option [value]="c.id">{{ c.name }}</option>
            }
          </select>
          <input type="month" name="month" [(ngModel)]="month" />
          <button type="button" (click)="request()">Solicitar acceso</button>
        </div>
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
          <th>Solicitada</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        @for (r of requests(); track r.id) {
          <tr>
            <td>{{ churchName(r.church_id) }}</td>
            <td>{{ r.period.slice(0, 7) }}</td>
            <td>{{ label(r.status) }}</td>
            <td>{{ r.created_at.slice(0, 10) }}</td>
            <td>
              @if (isZonal() && r.status === 'pending') {
                <button type="button" (click)="decide(r, true)">Aprobar</button>
                <button type="button" class="secondary" (click)="decide(r, false)">Rechazar</button>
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
  `,
})
export class AccessRequests {
  private api = inject(ApiService);
  private auth = inject(AuthService);
  isZonal = computed(() => this.auth.user()?.role === 'zonal');
  churches = signal<Church[]>([]);
  requests = signal<AccessRequest[]>([]);
  error = signal('');
  churchId = '';
  month = '';
  label = (s: string) => ACCESS_LABEL[s] ?? s;

  constructor() {
    this.api.churches().subscribe((c) => {
      this.churches.set(c);
      this.churchId = c[0]?.id ?? '';
    });
    this.reload();
  }
  private reload() {
    this.api.accessRequests().subscribe((r) => this.requests.set(r));
  }
  churchName(id: string) {
    return this.churches().find((c) => c.id === id)?.name ?? '';
  }

  request() {
    if (!this.churchId || !this.month) {
      this.error.set('Elige la iglesia y el mes.');
      return;
    }
    this.error.set('');
    this.api.requestAccess(this.churchId, this.month + '-01').subscribe({
      next: () => this.reload(),
      error: () => this.error.set('No se pudo enviar la solicitud.'),
    });
  }
  decide(r: AccessRequest, approve: boolean) {
    this.api
      .decideAccess(r.id, approve)
      .subscribe({ next: () => this.reload(), error: () => this.error.set('No se pudo registrar la decisión.') });
  }
}
