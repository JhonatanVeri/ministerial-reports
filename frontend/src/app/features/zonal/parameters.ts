import { only, showProblems, tooShort } from '../../shared/form-check';
import { tap } from 'rxjs';
import { HttpClient } from '@angular/common/http';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { environment } from '../../../environments/environment';
import { ApiService } from '../../core/api.service';
import { Church, PARAM_LABEL, Parameter, Rubro, Zone } from '../../core/models';
import { Dialogs, Modal } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';
import { capitalize, dayName, monthName } from '../../shared/dates';

const DEFAULT_PARAMS = [
  { key: 'district_pct', value: 1000, round_to: 1000 },
  { key: 'finca_pct', value: 100, round_to: 100 },
  { key: 'deadline_day', value: 5, round_to: 0 },
];

@Component({
  selector: 'app-parameters',
  imports: [Loading, FormsModule, Icon, Modal, PageHeader],
  template: `
    <app-page-header icon="sliders" heading="Parámetros de la zona">
      <button data-tour="new-rubro" type="button" [disabled]="!hasZone()" (click)="newRubro()">
        <app-icon name="plus" /> Nuevo rubro
      </button>
    </app-page-header>
    @if (load$.ready() && !hasZone()) {
      <section class="card">
        <p>No tienes una zona asignada. Pídesela al administrador.</p>
      </section>
    } @else if (load$.ready()) {
      <section class="card">
        <h2>Porcentajes y fecha límite</h2>
        <table>
          <thead>
            <tr>
              <th>Parámetro</th>
              <th>Valor</th>
              <th>Redondeo</th>
              <th>Desde</th>
              <th>Hasta</th>
              <th>Iglesia</th>
              <th><span class="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody>
            @for (d of initial(); track d.key) {
              <tr>
                <td>{{ label(d.key) }}</td>
                <td>{{ d.key === 'deadline_day' ? 'Día ' + d.value : d.value / 100 + ' %' }}</td>
                <td>{{ d.round_to || '' }}</td>
                <td colspan="2"><span class="pill">Valor inicial del sistema</span></td>
                <td>Toda la zona</td>
                <td>
                  <button type="button" class="secondary" (click)="change(d.key, d.value, d.round_to)">Cambiar</button>
                </td>
              </tr>
            }
            @for (p of params(); track p.id) {
              <tr>
                <td>{{ label(p.key) }}</td>
                <td>{{ shown(p) }}</td>
                <td>{{ p.round_to || '' }}</td>
                <td>{{ dayName(p.valid_from) }}</td>
                <td>{{ p.valid_to ? dayName(p.valid_to) : 'vigente' }}</td>
                <td>{{ churchName(p.church_id) }}</td>
                <td>
                  @if (!p.valid_to) {
                    <button
                      type="button"
                      class="secondary"
                      (click)="change(p.key, p.value, p.round_to ?? 0, p.church_id)"
                    >
                      Cambiar
                    </button>
                  }
                </td>
              </tr>
            }
          </tbody>
        </table>
        <h3>Cambiar un valor</h3>
        <p class="hint">El cambio aplica desde el mes indicado; los meses anteriores no se modifican.</p>
        <div class="row form-row">
          <label
            >Parámetro
            <select name="key" [(ngModel)]="form.key">
              <option value="district_pct">Porcentaje Distrito (%)</option>
              <option value="finca_pct">Fondo E. Finca (%)</option>
              <option value="deadline_day">Día límite (1-28)</option>
            </select>
          </label>
          <label
            >Valor <b class="req" aria-hidden="true">*</b>
            <input required type="number" name="value" step="0.01" min="0" [(ngModel)]="form.value" />
          </label>
          <label
            >Redondeo <small class="hint">(ej. 1000)</small>
            <input type="number" name="round" min="0" [(ngModel)]="form.round_to" />
          </label>
          <label
            >Desde el mes <b class="req" aria-hidden="true">*</b>
            <input required type="month" name="from" [(ngModel)]="form.valid_from" />
          </label>
          <label
            >Aplica a
            <select name="church" [(ngModel)]="form.church_id">
              <option [ngValue]="null">Toda la zona</option>
              @for (c of churches(); track c.id) {
                <option [ngValue]="c.id">{{ c.name }}</option>
              }
            </select>
          </label>
          <button data-tour="save-param" type="button" (click)="saveParam()">Guardar</button>
        </div>
      </section>

      <section class="card">
        <h2>Archivo de comprobantes en Google Drive</h2>
        <p class="hint">
          Los comprobantes de más de 90 días se copian a la cuenta de Drive de la zona y se borran del almacenamiento de
          trabajo. Estado:
          <strong>{{
            drive()?.configured ? 'conectado (carpeta ' + drive()?.folder_id + ')' : 'sin configurar'
          }}</strong>
        </p>
        <p class="hint">
          La conexión con Drive la hace el administrador del sistema; si dice «sin configurar», pídesela.
        </p>
      </section>

      <section class="card">
        <h2>Rubros de gastos</h2>
        <table>
          <thead>
            <tr>
              <th>Nombre</th>
              <th>Tipo</th>
              <th>Aplica a</th>
              <th>Desde</th>
              <th>Hasta</th>
              <th><span class="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody>
            @for (r of rubros(); track r.id) {
              <tr>
                <td>{{ r.name }}</td>
                <td>
                  {{ r.kind === 'percent' ? r.value_bp / 100 + ' %' : 'Valor libre'
                  }}{{ r.is_sent ? ' · se envía' : '' }}
                </td>
                <td>{{ r.applies_to_all ? 'Todas' : r.church_ids.length + ' iglesias' }}</td>
                <td>{{ capitalize(monthName(r.first_period)) }}</td>
                <td>{{ r.last_period ? capitalize(monthName(r.last_period)) : 'permanente' }}</td>
                <td>
                  <button type="button" class="secondary" (click)="editRubro(r)">Editar</button>
                  @if (!finished(r)) {
                    <button type="button" class="secondary" (click)="end(r)">Terminar</button>
                  } @else {
                    <button type="button" class="secondary" (click)="reopen(r)">Reactivar</button>
                  }
                </td>
              </tr>
            } @empty {
              <tr>
                <td colspan="6" class="empty-row">Aún no hay rubros de gastos. Crea el primero con «Nuevo rubro».</td>
              </tr>
            }
          </tbody>
        </table>
      </section>
      @if (addingRubro()) {
        <app-modal [heading]="editingRubro ? 'Editar rubro' : 'Nuevo rubro'" (closed)="addingRubro.set(false)">
          @if (editingRubro) {
            <p class="hint">
              El tipo y el mes de inicio no cambian. Los informes ya enviados conservan lo que enviaron; los demás usan
              los valores nuevos.
            </p>
          }
          <div class="row">
            <input required name="rname" placeholder="Nombre * (ej. Ofrenda terremoto)" [(ngModel)]="rubro.name" />
            <select name="rkind" [disabled]="!!editingRubro" [(ngModel)]="rubro.kind">
              <option value="free_amount">Valor libre</option>
              <option value="percent">Porcentaje</option>
            </select>
            @if (rubro.kind === 'percent') {
              <input
                type="number"
                name="rpct"
                step="0.01"
                min="0"
                placeholder="% sobre ingresos"
                [(ngModel)]="rubro.percent"
              />
            }
            @if (!editingRubro) {
              <input
                type="number"
                name="rmonths"
                min="1"
                placeholder="Meses (vacío = permanente)"
                [(ngModel)]="rubro.months"
              />
            }
            <label><input type="checkbox" name="rsent" [(ngModel)]="rubro.is_sent" /> Se envía</label>
            <label><input type="checkbox" name="rall" [(ngModel)]="rubro.all" /> Todas las iglesias</label>
          </div>
          @if (!rubro.all) {
            <fieldset>
              @for (c of churches(); track c.id) {
                <label
                  ><input type="checkbox" [checked]="rubro.churches.has(c.id)" (change)="toggle(c.id)" />
                  {{ c.name }}</label
                >
              }
            </fieldset>
          }
          <button type="button" (click)="createRubro()">{{ editingRubro ? 'Guardar cambios' : 'Crear rubro' }}</button>
        </app-modal>
      }
    } @else {
      <app-loading [state]="load$" kind="form" />
    }
  `,
})
export class Parameters {
  monthName = monthName;
  dayName = dayName;
  capitalize = capitalize;
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  load$ = new LoadState();
  private api = inject(ApiService);
  private zone!: Zone;
  hasZone = signal(false);
  params = signal<Parameter[]>([]);
  rubros = signal<Rubro[]>([]);
  churches = signal<Church[]>([]);
  drive = signal<{ configured: boolean; folder_id: string | null } | null>(null);
  private dialogs = inject(Dialogs);
  addingRubro = signal(false);
  /** The rubro being edited; null while creating a new one. */
  editingRubro: Rubro | null = null;
  label = (k: string) => PARAM_LABEL[k] ?? k;
  form = {
    key: 'district_pct',
    value: null as number | null,
    round_to: 0,
    valid_from: '',
    church_id: null as string | null,
  };
  rubro = {
    name: '',
    kind: 'free_amount',
    percent: null as number | null,
    months: null as number | null,
    is_sent: true,
    all: true,
    churches: new Set<string>(),
  };

  constructor() {
    inject(HttpClient)
      .get<Zone[]>(`${environment.apiUrl}/zones`)
      .pipe(tap({ error: (e) => this.load$.failed.set(e.status) }))
      .subscribe((zones) => {
        this.zone = zones[0];
        this.hasZone.set(!!zones[0]);
        if (zones[0]) this.reload();
        else this.load$.done();
      });
    this.api.churches().subscribe({
      next: (c) => this.churches.set(c),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
  }
  private reload() {
    this.api
      .parameters(this.zone.id)
      .pipe(this.load$.track())
      .subscribe({ next: (p) => this.params.set(p), error: () => undefined });
    this.api.rubros(this.zone.id).subscribe({
      next: (r) => this.rubros.set(r),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
    this.api.zoneDrive(this.zone.id).subscribe({
      next: (d) => this.drive.set(d),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
  }
  private say(text: string, error = false) {
    if (error) this.dialogs.error(text);
    else this.dialogs.success(text);
  }
  private detail(e: { error?: { detail?: unknown } }, fallback: string) {
    return typeof e.error?.detail === 'string' ? e.error.detail : fallback;
  }
  churchName(id: string | null) {
    return id ? (this.churches().find((c) => c.id === id)?.name ?? '') : 'Toda la zona';
  }
  /** Values the system uses until the zone sets its own (10 %, 1 %, day 5): shown so they can be changed. */
  initial = computed(() =>
    DEFAULT_PARAMS.filter((d) => !this.params().some((p) => p.key === d.key && !p.church_id && !p.valid_to)),
  );
  /** Pre-fills the form below with the current value so it only has to be edited. */
  change(key: string, value: number, round_to: number, church_id: string | null = null) {
    const today = new Date();
    this.form = {
      key,
      value: key === 'deadline_day' ? value : value / 100,
      round_to,
      valid_from: `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}`,
      church_id,
    };
    this.host.nativeElement.querySelector('[data-tour="save-param"]')?.scrollIntoView({ block: 'center' });
  }
  shown(p: Parameter) {
    return p.key === 'deadline_day' ? 'Día ' + p.value : p.value / 100 + ' %';
  }
  toggle(id: string) {
    const selected = this.rubro.churches;
    if (selected.has(id)) selected.delete(id);
    else selected.add(id);
  }

  saveParam() {
    const day = this.form.key === 'deadline_day';
    const typed = this.form.value;
    const outOfRange = (v: number) =>
      day
        ? (!Number.isInteger(v) || v < 1 || v > 28) && 'El día límite va de 1 a 28.'
        : (v < 0 || v > 100) && 'El porcentaje va de 0 a 100.';
    const problems = only({
      value: typed === null ? 'Escribe el valor.' : outOfRange(typed),
      from: !this.form.valid_from && 'Elige desde qué mes aplica.',
    });
    if (!showProblems(this.host.nativeElement, problems) || typed === null) return;
    // percentages are typed as % and stored as basis points
    const value = day ? typed : Math.round(typed * 100);
    this.api.putParameter(this.zone.id, { ...this.form, value, valid_from: this.form.valid_from + '-01' }).subscribe({
      next: () => {
        this.say('Parámetro actualizado.');
        this.reload();
      },
      error: (e) => this.say(this.detail(e, 'No se pudo guardar el parámetro.'), true),
    });
  }
  newRubro() {
    this.editingRubro = null;
    this.rubro = {
      name: '',
      kind: 'free_amount',
      percent: null,
      months: null,
      is_sent: true,
      all: true,
      churches: new Set(),
    };
    this.addingRubro.set(true);
  }
  editRubro(r: Rubro) {
    this.editingRubro = r;
    this.rubro = {
      name: r.name,
      kind: r.kind,
      percent: r.kind === 'percent' ? r.value_bp / 100 : null,
      months: null,
      is_sent: r.is_sent,
      all: r.applies_to_all,
      churches: new Set(r.church_ids),
    };
    this.addingRubro.set(true);
  }
  /** A temporary rubro that is still running can be ended; only a past one is reopened. */
  finished(r: Rubro) {
    const now = new Date();
    const month = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-01`;
    return !!r.last_period && r.last_period < month;
  }
  reopen(r: Rubro) {
    this.api.reopenRubro(r.id).subscribe({
      next: () => {
        this.say('Rubro reactivado: se aplica de nuevo, sin fecha de fin.');
        this.reload();
      },
      error: (e) => this.say(this.detail(e, 'No se pudo reactivar el rubro.'), true),
    });
  }
  createRubro() {
    const r = this.rubro;
    const months = r.months;
    const problems = only({
      rname: tooShort(r.name, 2) && 'Escribe el nombre del rubro.',
      rpct:
        r.kind === 'percent' && !((r.percent ?? 0) > 0 && (r.percent ?? 0) <= 100) && 'Un porcentaje entre 0 y 100.',
      rmonths: !!months && (!Number.isInteger(months) || months < 1 || months > 120) && 'Entre 1 y 120 meses.',
      rall: !r.all && !r.churches.size && 'Marca «Todas las iglesias» o elige al menos una.',
    });
    if (!showProblems(this.host.nativeElement, problems)) return;
    const body = {
      name: r.name,
      kind: r.kind,
      is_sent: r.is_sent,
      applies_to_all: r.all,
      church_ids: [...r.churches],
      value_bp: r.kind === 'percent' ? Math.round((r.percent ?? 0) * 100) : 0,
      duration_months: r.months || null,
    };
    const editing = this.editingRubro;
    const request = editing
      ? this.api.editRubro(editing.id, {
          name: body.name,
          value_bp: body.value_bp,
          round_to: editing.round_to,
          is_sent: body.is_sent,
          applies_to_all: body.applies_to_all,
          church_ids: body.church_ids,
        })
      : this.api.createRubro(this.zone.id, body);
    request.subscribe({
      next: () => {
        this.say(editing ? 'Rubro actualizado.' : 'Rubro creado.');
        this.rubro.name = '';
        this.addingRubro.set(false);
        this.reload();
      },
      error: (e) => this.say(this.detail(e, 'No se pudo guardar el rubro. Revisa los datos.'), true),
    });
  }
  async end(r: Rubro) {
    const yes = await this.dialogs.confirm({
      title: 'Terminar rubro',
      message: `"${r.name}" dejará de aplicarse desde este mes.`,
      confirmLabel: 'Terminar',
      danger: true,
    });
    if (!yes) return;
    this.api.endRubro(r.id).subscribe({
      next: () => {
        this.say('Rubro terminado desde este mes.');
        this.reload();
      },
      error: (e) => this.say(this.detail(e, 'No se pudo terminar el rubro.'), true),
    });
  }
}
