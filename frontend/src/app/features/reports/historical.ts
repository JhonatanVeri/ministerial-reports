import { Problems, showProblems } from '../../shared/form-check';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { EMPTY, Subject, catchError, switchMap } from 'rxjs';
import { HttpErrorResponse } from '@angular/common/http';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Church } from '../../core/models';
import { Dialogs } from '../../shared/dialogs';
import { PageHeader } from '../../shared/ui';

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
import { LoadState, Loading } from '../../shared/loading';

@Component({
  selector: 'app-historical',
  imports: [Loading, FormsModule, PageHeader],
  template: `
    <app-page-header icon="history" heading="Totales de meses anteriores" />
    @if (load$.ready()) {
      <p class="hint">
        Para los meses previos al sistema, escribe solo los totales (sin detalle). Se suman al tablero de la zona, pero
        no cuentan como informe recibido. Un mes que ya tiene informe completo no se puede cargar aquí.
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
      <div class="toolbar">
        <select name="year" aria-label="Filtrar por año" [ngModel]="year()" (ngModelChange)="year.set($event)">
          <option value="">Todos los años</option>
          @for (y of years; track y) {
            <option [value]="y">{{ y }}</option>
          }
        </select>
      </div>
      <table>
        <thead>
          <tr>
            <th>Mes</th>
            <th>Diezmos</th>
            <th>Ofrendas</th>
            <th>Gastos</th>
            <th>Total entradas</th>
            <th><span class="sr-only">Acciones</span></th>
          </tr>
        </thead>
        <tbody>
          @for (r of shown(); track r.period) {
            <tr>
              <td>{{ r.label }}</td>
              <td>
                <input
                  type="number"
                  min="0"
                  step="1"
                  [name]="'t' + r.period"
                  [attr.name]="'t' + r.period"
                  [attr.aria-label]="'Diezmos de ' + r.label"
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
                  [attr.aria-label]="'Ofrendas de ' + r.label"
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
                  [attr.aria-label]="'Gastos de ' + r.label"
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
        <button data-tour="historical-save" type="button" (click)="save()">Guardar totales</button>
      }
      <p class="hint">Valores en pesos colombianos, sin puntos ni comas.</p>
    } @else {
      <app-loading [state]="load$" />
    }
  `,
})
export class Historical {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  load$ = new LoadState();
  private api = inject(ApiService);
  private auth = inject(AuthService);
  churches = signal<Church[]>([]);
  churchId = signal('');
  rows = signal<Row[]>(this.emptyRows());
  private dialogs = inject(Dialogs);
  year = signal('');
  years = [...new Set(this.emptyRows().map((r) => r.period.slice(0, 4)))];
  // filtering only hides rows: saving still covers every month that has values
  shown = computed(() => this.rows().filter((r) => r.period.startsWith(this.year())));
  canEdit = computed(() => this.auth.user()?.role === 'pastor');

  constructor() {
    // switchMap: the answer for a church picked before must never fill the table of this one
    this.wanted
      .pipe(
        switchMap((id) =>
          this.api.historical(id).pipe(
            this.load$.track(),
            catchError(() => {
              if (this.load$.ready()) this.dialogs.error('No se pudieron cargar los meses. Revisa tu conexión.');
              return EMPTY;
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((saved) => this.fill(saved));
    this.api.churches().subscribe({
      next: (list) => {
        this.churches.set(list);
        if (list[0]) this.pick(list[0].id);
        else this.load$.done();
      },
      error: (e) => this.load$.failed.set(e.status),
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
    if (error) this.dialogs.error(text);
    else this.dialogs.success(text);
  }
  pick(id: string) {
    this.churchId.set(id);
    this.load();
  }
  private wanted = new Subject<string>();
  private load() {
    this.rows.set(this.emptyRows());
    this.wanted.next(this.churchId());
  }
  private fill(saved: { period: string; tithes: number; offerings: number; total_expenses: number }[]) {
    const byPeriod = new Map(saved.map((s) => [s.period, s]));
    this.rows.set(
      this.emptyRows().map((r) => {
        const s = byPeriod.get(r.period);
        return s
          ? { ...r, tithes: s.tithes, offerings: s.offerings, total_expenses: s.total_expenses, saved: true }
          : r;
      }),
    );
  }
  async save() {
    const emptied = this.rows().find(
      (r) => r.saved && r.tithes === null && r.offerings === null && r.total_expenses === null,
    );
    if (emptied) {
      this.say(`Para borrar ${emptied.label} usa «Quitar»; dejarlo en blanco no lo borra.`, true);
      return;
    }
    const months = this.rows()
      .filter((r) => r.tithes !== null || r.offerings !== null || r.total_expenses !== null)
      .map((r) => ({
        period: r.period,
        tithes: Number(r.tithes ?? 0),
        offerings: Number(r.offerings ?? 0),
        total_expenses: Number(r.total_expenses ?? 0),
      }));
    const bad = (v: number) => !Number.isInteger(v) || v < 0 || v > 1_000_000_000;
    const problems: Problems = {};
    for (const m of months) {
      if (bad(m.tithes)) problems['t' + m.period] = 'Sin puntos, comas ni signos.';
      if (bad(m.offerings)) problems['o' + m.period] = 'Sin puntos, comas ni signos.';
      if (bad(m.total_expenses)) problems['e' + m.period] = 'Sin puntos, comas ni signos.';
    }
    if (!showProblems(this.host.nativeElement, problems)) return;
    if (!months.length) {
      this.say('Escribe al menos un mes.', true);
      return;
    }
    const partial = this.rows().filter((r) => {
      const typed = [r.tithes, r.offerings, r.total_expenses].filter((v) => v !== null).length;
      return typed > 0 && typed < 3;
    });
    if (
      partial.length &&
      !(await this.dialogs.confirm({
        title: 'Meses incompletos',
        message: `En ${partial.map((r) => r.label).join(', ')} las casillas vacías se guardarán como cero.`,
        confirmLabel: 'Guardar así',
      }))
    )
      return;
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
  async remove(r: Row) {
    const yes = await this.dialogs.confirm({
      title: 'Quitar mes',
      message: `Se borrarán los totales de ${r.label}.`,
      confirmLabel: 'Quitar',
      danger: true,
    });
    if (!yes) return;
    this.api.deleteHistorical(this.churchId(), r.period).subscribe({
      next: () => {
        this.say(`Se quitó ${r.label}.`);
        this.load();
      },
      error: () => this.say('No se pudo quitar.', true),
    });
  }
}
