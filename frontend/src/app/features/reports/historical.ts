import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Church } from '../../core/models';
import { Icon } from '../../shared/icon';

interface Row {
  period: string;
  label: string;
  tithes: number | null;
  offerings: number | null;
  total_expenses: number | null;
  saved: boolean;
}

const MONTH_NAMES = [
  'enero',
  'febrero',
  'marzo',
  'abril',
  'mayo',
  'junio',
  'julio',
  'agosto',
  'septiembre',
  'octubre',
  'noviembre',
  'diciembre',
];

@Component({
  selector: 'app-historical',
  imports: [FormsModule, Icon],
  template: `
    <h1 class="title-icon"><app-icon name="history" /> Totales de meses anteriores</h1>
    <p class="hint">
      Para los meses previos al sistema, escribe solo los totales (sin detalle). Se suman al tablero de la zona, pero no
      cuentan como informe recibido. Un mes que ya tiene informe completo no se puede cargar aquí.
    </p>
    @if (churches().length > 1) {
      <label
        >Iglesia
        <select name="church" [ngModel]="churchId()" (ngModelChange)="pick($event)">
          @for (c of churches(); track c.id) {
            <option [value]="c.id">{{ c.name }}</option>
          }
        </select>
      </label>
    }
    @if (message()) {
      <p [class]="isError() ? 'error' : 'ok'" role="status">{{ message() }}</p>
    }
    <table>
      <thead>
        <tr>
          <th>Mes</th>
          <th>Diezmos</th>
          <th>Ofrendas</th>
          <th>Gastos</th>
          <th>Total entradas</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        @for (r of rows(); track r.period) {
          <tr>
            <td>{{ r.label }}</td>
            <td>
              <input
                type="number"
                min="0"
                step="1"
                [name]="'t' + r.period"
                [attr.name]="'t' + r.period"
                [(ngModel)]="r.tithes"
                [disabled]="!canEdit()"
              />
            </td>
            <td>
              <input
                type="number"
                min="0"
                step="1"
                [name]="'o' + r.period"
                [attr.name]="'o' + r.period"
                [(ngModel)]="r.offerings"
                [disabled]="!canEdit()"
              />
            </td>
            <td>
              <input
                type="number"
                min="0"
                step="1"
                [name]="'e' + r.period"
                [attr.name]="'e' + r.period"
                [(ngModel)]="r.total_expenses"
                [disabled]="!canEdit()"
              />
            </td>
            <td>{{ (r.tithes ?? 0) + (r.offerings ?? 0) }}</td>
            <td>
              @if (r.saved && canEdit()) {
                <button type="button" class="secondary danger" (click)="remove(r)">Quitar</button>
              }
            </td>
          </tr>
        }
      </tbody>
    </table>
    @if (canEdit()) {
      <button type="button" (click)="save()">Guardar totales</button>
    }
    <p class="hint">Valores en pesos colombianos, sin puntos ni comas.</p>
  `,
})
export class Historical {
  private api = inject(ApiService);
  private auth = inject(AuthService);
  churches = signal<Church[]>([]);
  churchId = signal('');
  rows = signal<Row[]>(this.emptyRows());
  message = signal('');
  isError = signal(false);
  canEdit = computed(() => this.auth.user()?.role === 'pastor');

  constructor() {
    this.api.churches().subscribe((list) => {
      this.churches.set(list);
      if (list[0]) this.pick(list[0].id);
    });
  }

  private emptyRows(): Row[] {
    const now = new Date();
    return Array.from({ length: 24 }, (_, i) => {
      const d = new Date(now.getFullYear(), now.getMonth() - 1 - i, 1);
      const period = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-01`;
      return {
        period,
        label: `${MONTH_NAMES[d.getMonth()]} ${d.getFullYear()}`,
        tithes: null,
        offerings: null,
        total_expenses: null,
        saved: false,
      };
    });
  }
  private say(text: string, error = false) {
    this.message.set(text);
    this.isError.set(error);
  }
  pick(id: string) {
    this.churchId.set(id);
    this.message.set('');
    this.load();
  }
  private load() {
    this.api.historical(this.churchId()).subscribe((saved) => {
      const byPeriod = new Map(saved.map((s) => [s.period, s]));
      this.rows.set(
        this.emptyRows().map((r) => {
          const s = byPeriod.get(r.period);
          return s
            ? { ...r, tithes: s.tithes, offerings: s.offerings, total_expenses: s.total_expenses, saved: true }
            : r;
        }),
      );
    });
  }
  save() {
    const months = this.rows()
      .filter((r) => r.tithes !== null || r.offerings !== null || r.total_expenses !== null)
      .map((r) => ({
        period: r.period,
        tithes: Number(r.tithes ?? 0),
        offerings: Number(r.offerings ?? 0),
        total_expenses: Number(r.total_expenses ?? 0),
      }));
    if (!months.length) {
      this.say('Escribe al menos un mes.', true);
      return;
    }
    this.api.saveHistorical(this.churchId(), months).subscribe({
      next: (saved) => {
        this.say(`Guardados ${saved.length} meses.`);
        this.load();
      },
      error: (e: HttpErrorResponse) =>
        this.say(
          e.status === 409 || e.status === 422
            ? (e.error?.detail ?? 'Hay un mes que no se puede cargar: revisa los datos.')
            : 'No se pudo guardar.',
          true,
        ),
    });
  }
  remove(r: Row) {
    this.api.deleteHistorical(this.churchId(), r.period).subscribe({
      next: () => {
        this.say(`Se quitó ${r.label}.`);
        this.load();
      },
      error: () => this.say('No se pudo quitar.', true),
    });
  }
}
