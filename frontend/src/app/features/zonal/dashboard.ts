import { tap } from 'rxjs';
import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { environment } from '../../../environments/environment';
import { ApiService } from '../../core/api.service';
import { Analytics, Zone, money } from '../../core/models';
import { Icon } from '../../shared/icon';

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
import { PageHeader } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';
import { monthName } from '../../shared/dates';

@Component({
  selector: 'app-dashboard',
  imports: [Loading, FormsModule, Icon, PageHeader],
  template: `
    <img class="page-flag" src="flag.png" alt="Bandera de la Iglesia Cuadrangular" width="280" height="312" />
    <app-page-header icon="chart" heading="Tablero de la zona" />
    @if (load$.ready()) {
      <p class="hint">
        Cuenta solo lo que ya marcaste como recibido, más los totales históricos cargados por los pastores.
      </p>
      <section class="card filters">
        <label
          >Desde <input type="month" name="start" [ngModel]="start()" (ngModelChange)="setRange($event, end())"
        /></label>
        <label
          >Hasta <input type="month" name="end" [ngModel]="end()" (ngModelChange)="setRange(start(), $event)"
        /></label>
        <span class="spacer"></span>
        <button data-tour="dash-export" type="button" class="secondary" (click)="download('xlsx')">
          <app-icon name="file" /> Consolidado Excel
        </button>
        <button type="button" class="secondary" (click)="download('pdf')">
          <app-icon name="file" /> Consolidado PDF
        </button>
      </section>
      <p class="hint">El consolidado exportable es del mes «Hasta».</p>
      @if (error()) {
        <p class="error" role="alert">{{ error() }}</p>
      }
      @if (data(); as d) {
        <section class="kpis">
          <div class="kpi">
            <span>Entradas</span><strong>{{ m(d.kpis.total_entries_total) }}</strong>
            @if (emptyMonth(); as month) {
              <small class="none">Sin informes recibidos en {{ month }}</small>
            } @else if (d.kpis.last_month?.entries_change_bp !== null && d.kpis.last_month) {
              <small [class.down]="d.kpis.last_month.entries_change_bp! < 0">
                {{ change(d.kpis.last_month.entries_change_bp!) }} vs. mes anterior
              </small>
            }
          </div>
          <div class="kpi">
            <span>Gastos</span><strong>{{ m(d.kpis.total_expenses_total) }}</strong>
          </div>
          <div class="kpi">
            <span>Total a enviar</span><strong>{{ m(d.kpis.total_to_send_total) }}</strong>
          </div>
          <div class="kpi">
            <span>Entregas a tiempo</span>
            <strong>{{ d.kpis.on_time_rate_bp === null ? '—' : pct(d.kpis.on_time_rate_bp) }}</strong>
            <small class="none"
              >{{ d.kpis.reports_received }} recibidos de {{ d.kpis.reports_expected }} esperados</small
            >
          </div>
        </section>

        <section class="card">
          <h2 class="title-icon"><app-icon name="chart" /> Entradas y gastos por mes</h2>
          @if (bars().length) {
            <svg viewBox="0 0 640 240" role="img" aria-label="Entradas y gastos por mes">
              @for (b of bars(); track b.label) {
                <rect [attr.x]="b.x" [attr.y]="b.yIn" width="22" [attr.height]="b.hIn" fill="#1b2a4a" />
                <rect [attr.x]="b.x + 24" [attr.y]="b.yOut" width="22" [attr.height]="b.hOut" fill="#9aa3b8" />
                <text [attr.x]="b.x + 23" y="232" text-anchor="middle" font-size="11" fill="#4b5365">
                  {{ b.label }}
                </text>
              }
              <line x1="0" y1="212" x2="640" y2="212" stroke="#c8ceda" />
            </svg>
            <p class="legend"><i class="sw navy"></i> Entradas <i class="sw grey"></i> Gastos</p>
          }
          <table>
            <thead>
              <tr>
                <th>Mes</th>
                <th>Entradas</th>
                <th>Gastos</th>
                <th>Informes</th>
              </tr>
            </thead>
            <tbody>
              @for (s of d.series; track s.period) {
                <tr>
                  <td>{{ monthLabel(s.period) }}</td>
                  <td>{{ m(s.total_entries) }}</td>
                  <td>{{ m(s.total_expenses) }}</td>
                  <td>
                    {{ s.counts.received }}/{{ s.counts.expected }}
                    @if (s.counts.historical) {
                      <small>(+{{ s.counts.historical }} históricos)</small>
                    }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </section>

        <section class="card">
          <h2 class="title-icon"><app-icon name="users" /> Comparación entre iglesias</h2>
          <table>
            <thead>
              <tr>
                <th>Iglesia</th>
                <th>Informes</th>
                <th>Atrasados</th>
                <th>Entradas</th>
                <th>Promedio mensual</th>
                <th>Diezmo por miembro</th>
              </tr>
            </thead>
            <tbody>
              @for (c of d.churches; track c.church_id) {
                <tr>
                  <td>{{ c.church_name }}</td>
                  <td>
                    {{ c.reports_received }}/{{ c.reports_expected }}
                    @if (c.historical_months) {
                      <small>(+{{ c.historical_months }} hist.)</small>
                    }
                  </td>
                  <td>{{ c.late_reports }}</td>
                  <td>{{ m(c.total_entries) }}</td>
                  <td>{{ m(c.avg_monthly_entries) }}</td>
                  <td>{{ c.tithe_per_member === null ? '—' : m(c.tithe_per_member) }}</td>
                </tr>
              }
            </tbody>
          </table>
        </section>

        @if (d.expenses_by_rubro.length) {
          <section class="card">
            <h2 class="title-icon"><app-icon name="file" /> Gastos por rubro</h2>
            @for (r of d.expenses_by_rubro; track r.name) {
              <div class="rubro">
                <span>{{ r.name }}</span>
                <div class="track"><div class="fill" [style.width.%]="r.share_bp / 100"></div></div>
                <span>{{ m(r.amount) }} · {{ pct(r.share_bp) }}</span>
              </div>
            }
          </section>
        }
      }
    } @else {
      <app-loading [state]="load$" />
    }
  `,
  styles: `
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 0.75rem;
      align-items: end;
    }
    .spacer {
      flex: 1;
    }
    .kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 0.75rem;
      margin: 1rem 0;
    }
    .kpi {
      background: var(--pearl);
      border: 1px solid var(--c-line);
      border-radius: 12px;
      padding: 0.9rem 1rem;
      display: grid;
      gap: 0.15rem;
    }
    .kpi span {
      color: var(--muted);
      font-size: 0.85rem;
    }
    .kpi strong {
      font-family: var(--serif);
      font-size: 1.4rem;
      color: var(--c);
    }
    .kpi small {
      color: var(--ok);
    }
    .kpi small.down {
      color: var(--err);
    }
    .kpi small.none {
      color: var(--muted);
    }
    svg {
      width: 100%;
      height: auto;
      max-height: 280px;
    }
    .legend {
      color: var(--muted);
      font-size: 0.85rem;
    }
    .sw {
      display: inline-block;
      width: 0.8rem;
      height: 0.8rem;
      border-radius: 2px;
      margin: 0 0.25rem 0 0.75rem;
      vertical-align: middle;
    }
    .sw.navy {
      background: #1b2a4a;
    }
    .sw.grey {
      background: #9aa3b8;
    }
    .rubro {
      display: grid;
      grid-template-columns: minmax(8rem, 1fr) 2fr minmax(9rem, auto);
      gap: 0.75rem;
      align-items: center;
      padding: 0.25rem 0;
    }
    .track {
      background: var(--c-soft);
      border-radius: 6px;
      height: 0.7rem;
    }
    .fill {
      background: var(--c);
      height: 100%;
      border-radius: 6px;
    }
    @media (max-width: 700px) {
      .rubro {
        grid-template-columns: 1fr;
      }
    }
  `,
})
export class Dashboard {
  load$ = new LoadState();
  private api = inject(ApiService);
  private zone = signal<Zone | null>(null);
  data = signal<Analytics | null>(null);
  error = signal('');
  start = signal(this.monthsAgo(6));
  end = signal(this.monthsAgo(1));
  m = money;

  bars = computed(() => {
    const series = this.data()?.series ?? [];
    const top = Math.max(1, ...series.map((s) => Math.max(s.total_entries, s.total_expenses)));
    const step = 640 / Math.max(series.length, 1);
    return series.map((s, i) => {
      const hIn = Math.round((s.total_entries / top) * 190);
      const hOut = Math.round((s.total_expenses / top) * 190);
      return {
        label: this.monthLabel(s.period),
        x: i * step + (step - 46) / 2,
        hIn,
        hOut,
        yIn: 212 - hIn,
        yOut: 212 - hOut,
      };
    });
  });

  constructor() {
    inject(HttpClient)
      .get<Zone[]>(`${environment.apiUrl}/zones`)
      .pipe(tap({ error: (e) => this.load$.failed.set(e.status) }))
      .subscribe((zones) => {
        this.zone.set(zones[0] ?? null);
        this.load();
        if (!zones[0]) this.load$.done();
      });
  }
  private monthsAgo(n: number) {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth() - n, 1).toISOString().slice(0, 7);
  }
  monthLabel(period: string) {
    return `${MONTHS[Number(period.slice(5, 7)) - 1]} ${period.slice(2, 4)}`;
  }
  /** Name of the last month of the range when nothing counts for it yet: comparing it would read as a collapse. */
  emptyMonth(): string | null {
    const last = this.data()?.series.at(-1);
    return last && !last.counts.received && !last.counts.historical ? monthName(last.period) : null;
  }
  pct(bp: number) {
    return `${(bp / 100).toFixed(bp % 100 === 0 ? 0 : 1)} %`;
  }
  change(bp: number) {
    return `${bp > 0 ? '+' : ''}${this.pct(bp)}`;
  }
  setRange(start: string, end: string) {
    this.start.set(start);
    this.end.set(end);
    this.load();
  }
  private load() {
    const z = this.zone();
    if (!z || !this.start() || !this.end()) return;
    this.api.analytics(z.id, this.start() + '-01', this.end() + '-01').subscribe({
      next: (d) => {
        this.load$.done();
        this.error.set('');
        this.data.set(d);
      },
      error: (e) => {
        if (e.status !== 422 && e.status !== 400) this.load$.failed.set(e.status);
        this.error.set('Revisa el rango: máximo 24 meses y «Desde» no puede ser posterior a «Hasta».');
      },
    });
  }
  download(format: 'xlsx' | 'pdf') {
    const z = this.zone();
    if (!z) return;
    this.api.exportConsolidated(z.id, this.end() + '-01', format).subscribe({
      next: (blob) => {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `consolidado-${this.end()}.${format}`;
        a.click();
        URL.revokeObjectURL(a.href);
      },
      error: () => this.error.set('No se pudo descargar. Revisa tu conexión.'),
    });
  }
}
