import { download as saveFile } from '../../shared/download';
import { DatePipe } from '@angular/common';
import { Component, DestroyRef, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { DraftStore } from '../../core/draft-store';
import { OfflineCache } from '../../core/offline-cache';
import { TourService } from '../../shared/tour';
import { reportProblems, sendProblems } from './report-check';
import { liveTotals, nextSunday } from './report-help';
import { Problems, showProblems } from '../../shared/form-check';
import { UploadQueue } from '../../core/upload-queue';
import { Receipts } from './receipts';
import { PendingService } from '../../core/pending';
import { Dialogs } from '../../shared/dialogs';
import { Help } from '../../shared/help';
import { LoadState, Loading } from '../../shared/loading';
import { Icon } from '../../shared/icon';
import { PageHeader, StatusPill } from '../../shared/ui';
import {
  Attachment,
  DirectoryEntry,
  Donor,
  EVENT_LABEL,
  Expense,
  Observation,
  Report,
  ReportDocument,
  ReportEvent,
  Service,
  money,
} from '../../core/models';
import { capitalize, monthName } from '../../shared/dates';

type Movement = { [K in keyof ReportDocument]: ReportDocument[K] extends number ? K : never }[keyof ReportDocument];
const MOVEMENTS: [Movement, string][] = [
  ['converts', 'Convertidos'],
  ['reinstated', 'Reintegrados'],
  ['integrated', 'Integrados'],
  ['transferred', 'Trasladados'],
  ['retired', 'Retirados'],
  ['baptized_water', 'Bautizados en agua'],
  ['baptized_spirit', 'Bautizados con el Espíritu Santo'],
  ['divine_healing', 'Sanidad divina'],
  ['lay_members', 'Miembros laicos'],
  ['deaths', 'Defunciones'],
  ['adherents', 'Adherentes'],
  ['active_members', 'Miembros activos'],
  ['inactive_members', 'Miembros inactivos'],
];

@Component({
  selector: 'app-report-form',
  imports: [DatePipe, Loading, FormsModule, Receipts, Help, Icon, PageHeader, StatusPill],
  template: `
    @if (report(); as r) {
      <app-page-header icon="file" [heading]="r.church_name + ' · ' + capitalize(monthName(r.period))">
        <app-status [status]="r.status" />
      </app-page-header>
      <p>
        @if (r.late_days > 0) {
          <span class="late">{{ r.late_days }} días de retraso</span>
        }
        @if (r.pending_update) {
          · cambios pendientes de enviar
        }
      </p>
      @for (o of observations(); track o.id) {
        @if (!o.resolved) {
          <p class="obs" role="note">
            Observación del pastor zonal: {{ o.text }}
            @if (fileName(o.attachment_id); as n) {
              (sobre el comprobante {{ n }})
            }
            @if (r.editable && !isZonal()) {
              <button type="button" class="secondary" (click)="resolve(o)">Ya la atendí</button>
            }
          </p>
        }
      }
      @if (cachedAt(); as when) {
        <p class="obs" role="note">
          Sin conexión: ves la última copia guardada en este dispositivo ({{ when }}). Puedes seguir escribiendo; los
          cambios quedan en este dispositivo: cuando vuelva internet, pulsa «Guardar».
        </p>
      }
      @if (unsynced()) {
        <p class="obs" role="note">Tienes cambios guardados en este dispositivo que aún no están en el servidor.</p>
      }
      <nav class="jump" aria-label="Secciones del informe">
        @for (s of sections; track s[0]) {
          <button type="button" class="secondary" (click)="goTo(s[0])">{{ s[1] }}</button>
        }
      </nav>
      <fieldset [disabled]="!r.editable || busy()" (input)="stash($event)" (change)="stash($event)">
        <section class="card" id="sec-data">
          <h2>Datos generales</h2>
          <label>Pastor <input name="pastor" [(ngModel)]="r.document.pastor_name" /></label>
          <label>Lugar <input name="place" [(ngModel)]="r.document.place" /></label>
          <div class="grid">
            @for (m of movements; track m[0]) {
              <label
                >{{ m[1] }} <input type="number" min="0" [name]="m[0]" [attr.name]="m[0]" [(ngModel)]="doc()[m[0]]"
              /></label>
            }
          </div>
        </section>

        <section class="card" id="sec-services">
          <h2>
            Cultos
            <app-help text="Un renglón por culto, con su fecha. Diezmos y ofrendas en pesos, sin puntos ni comas." />
          </h2>
          @for (s of r.document.services; track s.id; let i = $index) {
            <div class="row">
              <label class="cell"
                ><span>Fecha <b class="req" aria-hidden="true">*</b></span
                ><input
                  type="date"
                  [name]="'d' + i"
                  [attr.name]="'d' + i"
                  [min]="r.period"
                  [max]="lastDay(r.period)"
                  [(ngModel)]="s.date"
              /></label>
              <label class="cell"
                ><span>Tipo</span
                ><select [name]="'k' + i" [(ngModel)]="s.kind">
                  <option value="sunday">Domingo</option>
                  <option value="weekday">Entre semana</option>
                </select></label
              >
              <label class="cell"
                ><span>Adultos</span
                ><input
                  type="number"
                  min="0"
                  placeholder="Adultos"
                  [name]="'a' + i"
                  [attr.name]="'a' + i"
                  [(ngModel)]="s.adults"
              /></label>
              <label class="cell"
                ><span>Niños</span
                ><input
                  type="number"
                  min="0"
                  placeholder="Niños"
                  [name]="'c' + i"
                  [attr.name]="'c' + i"
                  [(ngModel)]="s.children"
              /></label>
              <label class="cell"
                ><span>Diezmos</span
                ><input
                  type="number"
                  min="0"
                  placeholder="Diezmos"
                  [name]="'t' + i"
                  [attr.name]="'t' + i"
                  [(ngModel)]="s.tithes"
                /><small class="money">{{ s.tithes ? m(s.tithes) : '' }}</small></label
              >
              <label class="cell"
                ><span>Ofrendas</span
                ><input
                  type="number"
                  min="0"
                  placeholder="Ofrendas"
                  [name]="'o' + i"
                  [attr.name]="'o' + i"
                  [(ngModel)]="s.offerings"
                /><small class="money">{{ s.offerings ? m(s.offerings) : '' }}</small></label
              >
              <button type="button" class="danger" (click)="remove(r.document.services, i)">Quitar</button>
            </div>
            <app-receipts
              [reportId]="r.id"
              lineType="service"
              [lineId]="s.id"
              [all]="files()"
              [editable]="r.editable"
              [persisted]="saved().has(s.id)"
              (changed)="loadFiles()"
            />
          }
          <button data-tour="r-services" type="button" class="secondary" (click)="addService()">Agregar culto</button>
          <label
            >Ofrenda especial dominical
            <app-help text="Se suma a las ofrendas de los cultos." />
            <input type="number" min="0" name="special" [(ngModel)]="r.document.special_sunday_offering"
          /></label>
        </section>

        <section class="card" id="sec-donors">
          <h2>
            Donantes
            <app-help text="Quienes diezmaron. La suma de sus valores debe ser igual a los diezmos del mes." />
          </h2>
          @for (d of r.document.donors; track d.id; let i = $index) {
            <div class="row">
              <label class="cell"
                ><span>Nombre <b class="req" aria-hidden="true">*</b></span
                ><input
                  placeholder="Nombre completo *"
                  list="known-donors"
                  (change)="fillDonor(d)"
                  [name]="'dn' + i"
                  [attr.name]="'dn' + i"
                  [(ngModel)]="d.full_name"
              /></label>
              <label class="cell"
                ><span>Cédula <b class="req" aria-hidden="true">*</b></span
                ><input placeholder="Cédula *" [name]="'dc' + i" [attr.name]="'dc' + i" [(ngModel)]="d.document_id"
              /></label>
              <label class="cell"
                ><span>Valor</span
                ><input
                  type="number"
                  min="0"
                  placeholder="Valor"
                  [name]="'dv' + i"
                  [attr.name]="'dv' + i"
                  [(ngModel)]="d.amount"
                /><small class="money">{{ d.amount ? m(d.amount) : '' }}</small></label
              >
              <button type="button" class="danger" (click)="remove(r.document.donors, i)">Quitar</button>
            </div>
          }
          <datalist id="known-donors">
            @for (p of people(); track p.id) {
              <option [value]="p.full_name">{{ p.document_id }}</option>
            }
          </datalist>
          @if (totals(); as t) {
            <p class="tally" [class.ok]="t.missing === 0" aria-live="polite">
              Diezmos: <b>{{ m(t.tithes) }}</b> · Donantes: <b>{{ m(t.donors) }}</b>
              @if (t.missing > 0) {
                · faltan <b>{{ m(t.missing) }}</b> por repartir
              } @else if (t.missing < 0) {
                · sobran <b>{{ m(-t.missing) }}</b>
              } @else {
                · ✓ coinciden
              }
            </p>
          }
          <button data-tour="r-donors" type="button" class="secondary" (click)="addDonor()">Agregar donante</button>
          <label
            >Ofrendas varias
            <app-help text="Debe ser igual al total de ofrendas del mes, incluida la especial dominical." />
            <input type="number" min="0" name="various" [(ngModel)]="r.document.various_offerings"
          /></label>
          @if (totals(); as t) {
            <p class="tally" [class.ok]="t.various === t.offerings" aria-live="polite">
              Ofrendas del mes: <b>{{ m(t.offerings) }}</b>
              @if (t.various === t.offerings) {
                · ✓ coinciden con «Ofrendas varias»
              } @else if (r.editable) {
                <button type="button" class="secondary" (click)="useOfferings(t.offerings)">Usar este total</button>
              }
            </p>
          }
          <p class="hint">
            Los datos personales se tratan según la Ley 1581 de 2012 y solo los ven el pastor de la iglesia y el pastor
            zonal.
          </p>
        </section>

        <section class="card" id="sec-expenses">
          <h2>
            Gastos
            <app-help
              text="Gastos del mes además de los porcentajes, que se calculan solos. Puedes adjuntar su comprobante después de guardar."
            />
          </h2>
          @for (e of r.document.expenses; track e.id; let i = $index) {
            <div class="row">
              <label class="cell"
                ><span>Concepto <b class="req" aria-hidden="true">*</b></span
                ><input
                  placeholder="Concepto *"
                  [name]="'en' + i"
                  [attr.name]="'en' + i"
                  [readOnly]="isRequired(e)"
                  [(ngModel)]="e.name"
              /></label>
              <label class="cell"
                ><span>Valor</span
                ><input
                  type="number"
                  min="0"
                  placeholder="Valor"
                  [name]="'ev' + i"
                  [attr.name]="'ev' + i"
                  [(ngModel)]="e.amount"
                /><small class="money">{{ e.amount ? m(e.amount) : '' }}</small></label
              >
              @if (isRequired(e)) {
                <small class="hint">Rubro de la zona</small>
              } @else {
                <button type="button" class="danger" (click)="remove(r.document.expenses, i)">Quitar</button>
              }
            </div>
            <app-receipts
              [reportId]="r.id"
              lineType="expense"
              [lineId]="e.id"
              [all]="files()"
              [editable]="r.editable"
              [persisted]="saved().has(e.id)"
              (changed)="loadFiles()"
            />
          }
          <button data-tour="r-expenses" type="button" class="secondary" (click)="addExpense()">Agregar gasto</button>
          <label
            >Balance del mes anterior
            <app-help text="Dinero que quedó en caja al cerrar el mes anterior. Se suma al balance de este mes." />
            <input type="number" name="prev" [(ngModel)]="r.document.previous_balance"
          /></label>
          @if ((r.carried_balance ?? r.document.previous_balance) !== r.document.previous_balance) {
            <p class="obs" role="note">
              El mes anterior cerró con {{ m(r.carried_balance!) }}.
              <button type="button" class="secondary" (click)="useCarried(r.carried_balance!)">Usar ese valor</button>
            </p>
          }
        </section>
      </fieldset>

      <section class="card" id="sec-summary">
        <h2 data-tour="r-summary">
          Resumen
          <app-help
            text="Balance en caja = balance anterior + entradas - gastos. Dineros a enviar = porcentaje del distrito, fondo E. Finca y demás rubros que se envían."
          />
        </h2>
        <dl>
          <dt>Diezmos</dt>
          <dd>{{ m(r.summary.tithes) }}</dd>
          <dt>Ofrendas</dt>
          <dd>{{ m(r.summary.offerings) }}</dd>
          <dt>Total entradas</dt>
          <dd>{{ m(r.summary.total_entries) }}</dd>
          <dt>Total gastos</dt>
          <dd>{{ m(r.summary.total_expenses) }}</dd>
          <dt>Balance en caja</dt>
          <dd>{{ m(r.summary.cash_balance) }}</dd>
          @for (l of r.summary.to_send; track l.name) {
            <dt>{{ l.name }}</dt>
            <dd>{{ m(l.amount) }}</dd>
          }
          <dt><strong>Dineros a enviar</strong></dt>
          <dd>
            <strong>{{ m(r.summary.total_to_send) }}</strong>
          </dd>
        </dl>
        @if (!r.summary.tithes_match || !r.summary.offerings_match) {
          <p class="error">Los donantes no coinciden con diezmos/ofrendas del mes. Revisa antes de enviar.</p>
        }
        <p class="hint">El resumen se actualiza al guardar.</p>
      </section>

      <div class="actions" [class.open]="downloads()">
        @if (r.editable) {
          <span class="state" [class.pending]="unsynced()" aria-live="polite">
            {{ unsynced() ? 'Cambios sin guardar' : 'Todo guardado' }}
          </span>
        }
        @if (r.editable) {
          <button data-tour="r-save" (click)="save()" [disabled]="busy()"><app-icon name="check" /> Guardar</button>
          <button data-tour="r-send" (click)="send()" [disabled]="busy()">
            <app-icon name="send" />
            {{ r.status === 'received' || r.pending_update ? 'Enviar actualización' : 'Enviar al pastor zonal' }}
          </button>
        }
        @if (isZonal() && r.status === 'received') {
          <input placeholder="Observaciones para el pastor" [(ngModel)]="observation" name="obs" />
          @if (files().length) {
            <select name="obsfile" [(ngModel)]="observationFile">
              <option [ngValue]="null">Sobre el reporte en general</option>
              @for (f of files(); track f.id) {
                <option [ngValue]="f.id">Comprobante: {{ f.original_name }}</option>
              }
            </select>
          }
          <button class="secondary" (click)="returnIt()">Devolver con observaciones</button>
        }
        @if (r.editable) {
          <button
            type="button"
            class="secondary more-btn"
            aria-label="Descargar"
            [attr.aria-expanded]="downloads()"
            (click)="downloads.set(!downloads())"
          >
            ⋯
          </button>
        }
        <button class="secondary" [class.extra]="r.editable" (click)="download('xlsx')">
          <app-icon name="file" /> Excel
        </button>
        <button class="secondary" [class.extra]="r.editable" (click)="download('pdf')">
          <app-icon name="file" /> PDF
        </button>
      </div>
      <section class="card">
        <h2>Historial de cambios</h2>
        <button type="button" class="secondary" (click)="toggleHistory()">
          {{ history() ? 'Ocultar' : 'Ver historial' }}
        </button>
        @if (history(); as events) {
          <ul>
            @for (ev of events; track ev.id) {
              <li>{{ ev.created_at | date: 'dd/MM/yyyy h:mm a' }} · {{ eventLabel(ev.event_type) }}</li>
            }
          </ul>
        }
      </section>
    } @else {
      <app-loading [state]="load$" kind="form" />
    }
  `,
})
export class ReportForm {
  monthName = monthName;
  capitalize = capitalize;
  /** Phone only: whether the download buttons are unfolded. */
  downloads = signal(false);
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  private api = inject(ApiService);
  private id = inject(ActivatedRoute).snapshot.paramMap.get('id')!;
  private auth = inject(AuthService);
  private router = inject(Router);
  isZonal = computed(() => this.auth.user()?.role === 'zonal');
  movements = MOVEMENTS;
  sections = [
    ['sec-data', 'Datos'],
    ['sec-services', 'Cultos'],
    ['sec-donors', 'Donantes'],
    ['sec-expenses', 'Gastos'],
    ['sec-summary', 'Resumen'],
  ];
  people = signal<DirectoryEntry[]>([]);
  report = signal<Report | null>(null);
  observations = signal<Observation[]>([]);
  private dialogs = inject(Dialogs);
  private pending = inject(PendingService);
  busy = signal(false);
  files = signal<Attachment[]>([]);
  saved = signal<Set<string>>(new Set());
  unsynced = signal(false);
  history = signal<ReportEvent[] | null>(null);
  fileName(id: string | null) {
    return id ? (this.files().find((f) => f.id === id)?.original_name ?? 'eliminado') : '';
  }
  eventLabel = (t: string) => EVENT_LABEL[t] ?? t;
  private drafts = inject(DraftStore);
  private cache = inject(OfflineCache);
  /** When set, the report on screen is the last copy kept on this device (saved at that time). */
  cachedAt = signal<string | null>(null);
  private uploads = inject(UploadQueue);
  private tour = inject(TourService);
  observation = '';
  observationFile: string | null = null;
  m = money;
  doc = computed(() => this.report()!.document);

  load$ = new LoadState();

  constructor() {
    this.load();
    const reconnected = () => {
      if (this.unsynced() && this.report()?.editable && !this.busy()) this.save();
      this.uploads.flush(this.id).then((n) => {
        if (n > 0) this.loadFiles();
      });
    };
    window.addEventListener('online', reconnected);
    inject(DestroyRef).onDestroy(() => window.removeEventListener('online', reconnected));
  }

  isRequired(line: Expense) {
    return !!line.rubro_id && !!this.report()?.required_rubro_ids?.includes(line.rubro_id);
  }
  lastDay(period: string) {
    const [year, month] = period.split('-').map(Number);
    return `${period.slice(0, 8)}${new Date(year, month, 0).getDate()}`;
  }
  useCarried(value: number) {
    this.report()!.document.previous_balance = value;
    this.stash();
  }
  totals() {
    const r = this.report();
    return r ? liveTotals(r.document) : null;
  }
  goTo(id: string) {
    this.host.nativeElement.querySelector(`#${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
  useOfferings(total: number) {
    this.report()!.document.various_offerings = total;
    this.stash();
  }
  fillDonor(donor: Donor) {
    const known = this.people().find((p) => p.full_name === donor.full_name);
    if (!known) {
      donor.directory_id = null; // the name no longer is the person picked before
      return;
    }
    donor.document_id = known.document_id;
    donor.directory_id = known.id;
    this.stash();
  }
  private focusNew(name: string) {
    setTimeout(() => this.host.nativeElement.querySelector<HTMLElement>(`[name="${name}"]`)?.focus());
  }

  toggleHistory() {
    if (this.history()) {
      this.history.set(null);
      return;
    }
    this.api.history(this.id).subscribe({
      next: (h) => this.history.set(h),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
  }
  resolve(o: Observation) {
    this.api.resolveObservation(this.id, o.id).subscribe({
      next: () => this.observations.update((list) => list.map((x) => (x.id === o.id ? { ...x, resolved: true } : x))),
      error: (e) => this.fail(this.detail(e, 'No se pudo marcar la observación.')),
    });
  }

  loadFiles() {
    this.api.attachments(this.id).subscribe({ next: (f) => this.files.set(f), error: () => undefined });
  }
  /** Remember what the server already has, so receipts can only attach to saved rows. */
  private markSaved(r: Report) {
    this.saved.set(new Set([...r.document.services, ...r.document.expenses].map((x) => x.id)));
  }
  stash(event?: Event) {
    // picking a receipt file is not an edit of the report document
    if ((event?.target as HTMLInputElement | null)?.type === 'file') return;
    const r = this.report();
    if (!r?.editable) return;
    this.drafts.put(r.id, r.document, r.version);
    this.unsynced.set(true);
  }
  private applySaved(r: Report) {
    this.report.set(r);
    this.markSaved(r);
    this.cache.put('report:' + r.id, r); // the offline copy must not be older than what was saved
    this.drafts.clear(r.id);
    this.unsynced.set(false);
  }

  private load() {
    this.api.report(this.id).subscribe({
      next: (r) => {
        this.cache.put('report:' + r.id, r);
        void this.show(r);
      },
      error: async (e) => {
        // no connection: the last copy opened on this device is shown instead of an error
        const kept = e.status === 0 ? await this.cache.get<Report>('report:' + this.id) : null;
        if (!kept) {
          this.load$.failed.set(e.status);
          return;
        }
        this.cachedAt.set(new Date(kept.savedAt).toLocaleString('es-CO'));
        void this.show(kept.value);
      },
    });
    this.loadFiles();
    this.api.observations(this.id).subscribe({ next: (o) => this.observations.set(o), error: () => undefined });
  }
  private async show(r: Report) {
    const draft = r.editable ? await this.drafts.pending(r.id, r.version) : null;
    this.markSaved(r);
    let discard = false;
    // offline the screen shows an old copy, so a different version says nothing
    if (draft?.stale && !this.cachedAt()) {
      discard = await this.dialogs.confirm({
        title: 'Tienes cambios sin subir',
        message:
          'El informe cambió en el servidor después de que escribiste aquí. Con «Cancelar» ves tus cambios y, al ' +
          'guardar, reemplazan lo del servidor.',
        confirmLabel: 'Descartar mis cambios',
        danger: true,
      });
      if (discard) await this.drafts.clear(r.id);
    }
    if (draft && !discard) {
      r.document = draft.document;
      if (this.cachedAt()) r.version = Math.max(r.version, draft.version);
      else if (draft.stale) await this.drafts.put(r.id, r.document, r.version);
      this.unsynced.set(true);
    }
    this.report.set(r);
    if (r.editable) {
      this.tour.offer('report');
      // only a convenience: without it the names are typed by hand
      this.api.directory(r.church_id).subscribe({ next: (p) => this.people.set(p), error: () => undefined });
    }
    this.uploads.flush(r.id).then((n) => {
      if (n > 0) this.loadFiles();
    });
  }
  private ok(text: string) {
    this.dialogs.success(text);
    this.pending.refresh();
  }
  private complete(problems: Problems): boolean {
    return showProblems(this.host.nativeElement, problems);
  }
  private fail(text: string) {
    this.dialogs.error(text);
  }
  private detail(e: { status: number; error?: { detail?: unknown } }, fallback: string) {
    if (e.status === 409) return 'Alguien más modificó este reporte. Recarga la página para ver la última versión.';
    if (e.status === 422 && (e.error?.detail as { tithes_match?: boolean })?.tithes_match !== undefined)
      return 'Los donantes y las ofrendas varias deben coincidir con lo recaudado en los cultos.';
    return typeof e.error?.detail === 'string' ? e.error.detail : fallback;
  }

  private uid() {
    return crypto.randomUUID();
  }
  addService() {
    this.report.update((r) => {
      r!.document.services.push({
        id: this.uid(),
        date: nextSunday(
          r!.period,
          r!.document.services.map((s) => s.date),
        ),
        kind: 'sunday',
        adults: 0,
        children: 0,
        tithes: 0,
        offerings: 0,
      } satisfies Service);
      return r;
    });
    this.focusNew('a' + (this.report()!.document.services.length - 1));
  }
  addDonor() {
    this.report.update((r) => {
      r!.document.donors.push({
        id: this.uid(),
        full_name: '',
        document_id: '',
        amount: 0,
      } satisfies Partial<Donor> as Donor);
      return r;
    });
    this.focusNew('dn' + (this.report()!.document.donors.length - 1));
  }
  addExpense() {
    this.report.update((r) => {
      r!.document.expenses.push({
        id: this.uid(),
        name: '',
        amount: 0,
        is_sent: false,
      } satisfies Partial<Expense> as Expense);
      return r;
    });
    this.focusNew('en' + (this.report()!.document.expenses.length - 1));
  }
  async remove<T extends { id?: string }>(list: T[], index: number) {
    if (this.files().some((f) => f.line_id === list[index].id)) {
      const yes = await this.dialogs.confirm({
        title: 'Quitar renglón',
        message: 'Este renglón tiene comprobantes: al guardar se borrarán y no se pueden recuperar.',
        confirmLabel: 'Quitar',
        danger: true,
      });
      if (!yes) return;
    }
    list.splice(index, 1);
    this.stash(); // a removed row must not come back from the local draft
  }

  save() {
    const r = this.report()!;
    if (!this.complete(reportProblems(r.document))) return;
    this.busy.set(true);
    this.api.saveReport(r.id, r.document, r.version).subscribe({
      next: (saved) => {
        this.applySaved(saved);
        this.busy.set(false);
        this.ok('Guardado.');
      },
      error: (e) => {
        this.busy.set(false);
        this.fail(
          e.status === 0
            ? 'Sin conexión: tus cambios quedaron en este dispositivo. Cuando vuelva internet, abre el informe y guárdalo.'
            : this.detail(e, 'No se pudo guardar.'),
        );
      },
    });
  }
  async send() {
    const r = this.report()!;
    if (!r.document.services.length) {
      this.fail('Agrega al menos un culto con su fecha.');
      return;
    }
    if (!this.complete(sendProblems(r.document))) return;
    const yes = await this.dialogs.confirm({
      title: 'Enviar al pastor zonal',
      message: `Se enviará el informe de ${monthName(r.period)}. Revisa que los datos estén completos.`,
      confirmLabel: 'Enviar',
    });
    if (!yes) return;
    this.busy.set(true);
    this.api.saveReport(r.id, r.document, r.version).subscribe({
      next: (saved) =>
        this.api.submit(saved.id).subscribe({
          next: (sent) => {
            this.applySaved(sent);
            this.busy.set(false);
            this.ok('Reporte enviado.');
          },
          error: (e) => {
            this.applySaved(saved);
            this.busy.set(false);
            this.fail(this.detail(e, 'No se pudo enviar.'));
          },
        }),
      error: (e) => {
        this.busy.set(false);
        this.fail(
          e.status === 0
            ? 'Sin conexión: no se pudo enviar. Tus cambios siguen en este dispositivo.'
            : this.detail(e, 'No se pudo guardar.'),
        );
      },
    });
  }
  returnIt() {
    this.api.returnReport(this.id, this.observation, this.observationFile).subscribe({
      // once returned, the zonal can no longer open the report: back to the zone table
      next: () => {
        this.observation = '';
        this.dialogs.success('Informe devuelto.');
        this.router.navigateByUrl('/zone');
      },
      error: (e) => this.fail(this.detail(e, 'No se pudo devolver.')),
    });
  }
  download(format: 'xlsx' | 'pdf') {
    this.api.exportFile(this.id, format).subscribe({
      next: (blob) => {
        saveFile(blob, `reporte-${this.report()!.period.slice(0, 7)}.${format}`);
      },
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
  }
}
