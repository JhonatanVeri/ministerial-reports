import { Component, DestroyRef, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { DraftStore } from '../../core/draft-store';
import { TourService } from '../../shared/tour';
import { reportProblems, sendProblems } from './report-check';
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
  Donor,
  EVENT_LABEL,
  Expense,
  Observation,
  Report,
  ReportEvent,
  Service,
  money,
} from '../../core/models';

const MOVEMENTS: [string, string][] = [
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
  imports: [Loading, FormsModule, Receipts, Help, Icon, PageHeader, StatusPill],
  template: `
    @if (report(); as r) {
      <app-page-header icon="file" [heading]="r.church_name + ' · ' + r.period.slice(0, 7)">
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
      @if (unsynced()) {
        <p class="obs" role="note">Tienes cambios guardados en este dispositivo que aún no están en el servidor.</p>
      }
      <fieldset [disabled]="!r.editable" (input)="stash($event)" (change)="stash($event)">
        <section class="card">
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

        <section class="card">
          <h2>
            Cultos
            <app-help text="Un renglón por culto, con su fecha. Diezmos y ofrendas en pesos, sin puntos ni comas." />
          </h2>
          <p class="hint">Cada culto necesita su fecha <b class="req" aria-hidden="true">*</b></p>
          @for (s of r.document.services; track s.id; let i = $index) {
            <div class="row">
              <input type="date" [name]="'d' + i" [attr.name]="'d' + i" [(ngModel)]="s.date" />
              <select [name]="'k' + i" [(ngModel)]="s.kind">
                <option value="sunday">Domingo</option>
                <option value="weekday">Entre semana</option>
              </select>
              <input
                type="number"
                min="0"
                placeholder="Adultos"
                [name]="'a' + i"
                [attr.name]="'a' + i"
                [(ngModel)]="s.adults"
              />
              <input
                type="number"
                min="0"
                placeholder="Niños"
                [name]="'c' + i"
                [attr.name]="'c' + i"
                [(ngModel)]="s.children"
              />
              <input
                type="number"
                min="0"
                placeholder="Diezmos"
                [name]="'t' + i"
                [attr.name]="'t' + i"
                [(ngModel)]="s.tithes"
              />
              <input
                type="number"
                min="0"
                placeholder="Ofrendas"
                [name]="'o' + i"
                [attr.name]="'o' + i"
                [(ngModel)]="s.offerings"
              />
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

        <section class="card">
          <h2>
            Donantes
            <app-help text="Quienes diezmaron. La suma de sus valores debe ser igual a los diezmos del mes." />
          </h2>
          @for (d of r.document.donors; track d.id; let i = $index) {
            <div class="row">
              <input
                placeholder="Nombre completo *"
                [name]="'dn' + i"
                [attr.name]="'dn' + i"
                [(ngModel)]="d.full_name"
              />
              <input placeholder="Cédula *" [name]="'dc' + i" [attr.name]="'dc' + i" [(ngModel)]="d.document_id" />
              <input
                type="number"
                min="0"
                placeholder="Valor"
                [name]="'dv' + i"
                [attr.name]="'dv' + i"
                [(ngModel)]="d.amount"
              />
              <button type="button" class="danger" (click)="remove(r.document.donors, i)">Quitar</button>
            </div>
          }
          <button data-tour="r-donors" type="button" class="secondary" (click)="addDonor()">Agregar donante</button>
          <label
            >Ofrendas varias
            <app-help text="Debe ser igual al total de ofrendas del mes, incluida la especial dominical." />
            <input type="number" min="0" name="various" [(ngModel)]="r.document.various_offerings"
          /></label>
          <p class="hint">
            Los datos personales se tratan según la Ley 1581 de 2012 y solo los ven el pastor de la iglesia y el pastor
            zonal.
          </p>
        </section>

        <section class="card">
          <h2>
            Gastos
            <app-help
              text="Gastos del mes además de los porcentajes, que se calculan solos. Puedes adjuntar su comprobante después de guardar."
            />
          </h2>
          @for (e of r.document.expenses; track e.id; let i = $index) {
            <div class="row">
              <input placeholder="Concepto *" [name]="'en' + i" [attr.name]="'en' + i" [(ngModel)]="e.name" />
              <input
                type="number"
                min="0"
                placeholder="Valor"
                [name]="'ev' + i"
                [attr.name]="'ev' + i"
                [(ngModel)]="e.amount"
              />
              <button type="button" class="danger" (click)="remove(r.document.expenses, i)">Quitar</button>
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
        </section>
      </fieldset>

      <section class="card">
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

      <div class="actions">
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
        <button class="secondary" (click)="download('xlsx')"><app-icon name="file" /> Excel</button>
        <button class="secondary" (click)="download('pdf')"><app-icon name="file" /> PDF</button>
      </div>
      <section class="card">
        <h2>Historial de cambios</h2>
        <button type="button" class="secondary" (click)="toggleHistory()">
          {{ history() ? 'Ocultar' : 'Ver historial' }}
        </button>
        @if (history(); as events) {
          <ul>
            @for (ev of events; track ev.id) {
              <li>{{ ev.created_at.slice(0, 16).replace('T', ' ') }} · {{ eventLabel(ev.event_type) }}</li>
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
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  private api = inject(ApiService);
  private id = inject(ActivatedRoute).snapshot.paramMap.get('id')!;
  private auth = inject(AuthService);
  private router = inject(Router);
  isZonal = computed(() => this.auth.user()?.role === 'zonal');
  movements = MOVEMENTS;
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
  private uploads = inject(UploadQueue);
  private tour = inject(TourService);
  observation = '';
  observationFile: string | null = null;
  m = money;
  doc = computed(() => this.report()!.document as unknown as Record<string, number>);

  load$ = new LoadState();

  constructor() {
    this.load();
    const reconnected = () => {
      if (this.unsynced() && this.report()?.editable) this.save();
      this.uploads.flush(this.id).then((n) => {
        if (n > 0) this.loadFiles();
      });
    };
    window.addEventListener('online', reconnected);
    inject(DestroyRef).onDestroy(() => window.removeEventListener('online', reconnected));
  }

  toggleHistory() {
    if (this.history()) {
      this.history.set(null);
      return;
    }
    this.api.history(this.id).subscribe((h) => this.history.set(h));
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
    this.drafts.clear(r.id);
    this.unsynced.set(false);
  }

  private load() {
    this.api.report(this.id).subscribe({
      next: async (r) => {
        const draft = r.editable ? await this.drafts.usable(r.id, r.version) : null;
        this.markSaved(r);
        if (draft) {
          r.document = draft.document;
          this.unsynced.set(true);
        }
        this.report.set(r);
        if (r.editable) this.tour.offer('report');
        this.uploads.flush(r.id).then((n) => {
          if (n > 0) this.loadFiles();
        });
      },
      error: (e) => {
        this.load$.failed.set(e.status);
      },
    });
    this.loadFiles();
    this.api.observations(this.id).subscribe({ next: (o) => this.observations.set(o), error: () => undefined });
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
        date: '',
        kind: 'sunday',
        adults: 0,
        children: 0,
        tithes: 0,
        offerings: 0,
      } as Service);
      return r;
    });
  }
  addDonor() {
    this.report.update((r) => {
      r!.document.donors.push({ id: this.uid(), full_name: '', document_id: '', amount: 0 } as Donor);
      return r;
    });
  }
  addExpense() {
    this.report.update((r) => {
      r!.document.expenses.push({ id: this.uid(), name: '', amount: 0, is_sent: false } as Expense);
      return r;
    });
  }
  remove<T>(list: T[], index: number) {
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
            ? 'Sin conexión: tus cambios quedaron en este dispositivo y se enviarán al volver internet.'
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
      message: `Se enviará el informe de ${r.period.slice(0, 7)}. Revisa que los datos estén completos.`,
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
    this.api.exportFile(this.id, format).subscribe((blob) => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = `reporte-${this.report()!.period.slice(0, 7)}.${format}`;
      a.click();
      URL.revokeObjectURL(a.href);
    });
  }
}
