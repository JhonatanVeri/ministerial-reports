import { Subscription } from 'rxjs';
import { download as saveFile } from '../../shared/download';
import { only, showProblems, tooShort } from '../../shared/form-check';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Church, DirectoryEntry } from '../../core/models';
import { Dialogs, Modal } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, matches, pageOf } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';

@Component({
  selector: 'app-directory',
  imports: [Loading, FormsModule, Icon, Modal, PageHeader, Pager],
  template: `
    <app-page-header
      icon="users"
      heading="Directorio de la iglesia"
      [subtitle]="load$.ready() ? (people().length === 1 ? '1 persona' : people().length + ' personas') : ''"
    >
      @if (load$.ready()) {
        <button type="button" class="secondary" (click)="exportList()"><app-icon name="file" /> Descargar Excel</button>
        @if (canEdit()) {
          <button data-tour="add-person" type="button" (click)="close(); adding.set(true)">
            <app-icon name="plus" /> Agregar persona
          </button>
        }
      }
    </app-page-header>
    @if (load$.ready()) {
      <label
        >Iglesia
        <select name="church" [ngModel]="church()?.id" (ngModelChange)="select($event)">
          @for (c of churches(); track c.id) {
            <option [value]="c.id">{{ c.name }}</option>
          }
        </select>
      </label>
      <p class="hint">
        {{
          canEdit()
            ? 'Las personas de este directorio las ven el pastor de la iglesia y, en modo lectura, el pastor zonal (Ley 1581 de 2012).'
            : 'Consulta de solo lectura: lo administra el pastor de cada iglesia. Los datos personales se tratan según la Ley 1581 de 2012.'
        }}
      </p>
      <div class="toolbar">
        <input
          type="search"
          name="search"
          aria-label="Buscar persona"
          placeholder="Buscar por nombre o cédula"
          [ngModel]="query()"
          (ngModelChange)="query.set($event); page.set(1)"
        />
        <select
          name="active"
          aria-label="Filtrar por estado"
          [ngModel]="onlyActive()"
          (ngModelChange)="onlyActive.set($event); page.set(1)"
        >
          <option [ngValue]="false">Todas las personas</option>
          <option [ngValue]="true">Solo activas</option>
        </select>
      </div>
      <table class="cards">
        <thead>
          <tr>
            <th>Nombre</th>
            <th>Cédula</th>
            <th>Dirección</th>
            <th>Activo</th>
            @if (canEdit()) {
              <th><span class="sr-only">Acciones</span></th>
            }
          </tr>
        </thead>
        <tbody>
          @for (p of shown(); track p.id) {
            <tr>
              <td data-label="Nombre">{{ p.full_name }}</td>
              <td data-label="Cédula">{{ p.document_id }}</td>
              <td data-label="Dirección">{{ p.address }}</td>
              <td data-label="Activo">
                <span class="switch-cell">
                  @if (canEdit()) {
                    <input
                      type="checkbox"
                      class="switch"
                      [attr.aria-label]="(p.is_active ? 'Desactivar a ' : 'Activar a ') + p.full_name"
                      [checked]="p.is_active"
                      (change)="toggle(p)"
                    />
                  }
                  {{ p.is_active ? 'Activo' : 'Inactivo' }}
                </span>
              </td>
              @if (canEdit()) {
                <td data-label="">
                  <button type="button" class="secondary" (click)="edit(p)"><app-icon name="edit" /> Editar</button>
                  <button type="button" class="danger" (click)="erase(p)">Suprimir</button>
                </td>
              }
            </tr>
          } @empty {
            <tr>
              <td [attr.colspan]="canEdit() ? 5 : 4">No hay personas para mostrar.</td>
            </tr>
          }
        </tbody>
      </table>
      <app-pager [total]="found().length" [(page)]="page" />
      @if (adding()) {
        <app-modal [heading]="editing() ? 'Editar persona' : 'Agregar persona'" (closed)="close()">
          <p class="hint">Los campos con <b class="req">*</b> son obligatorios.</p>
          <div class="form">
            <label
              >Nombre completo <b class="req" aria-hidden="true">*</b>
              <input required name="n" [(ngModel)]="draft.full_name"
            /></label>
            <label
              >Cédula <b class="req" aria-hidden="true">*</b> <input required name="d" [(ngModel)]="draft.document_id"
            /></label>
            <label>Dirección (opcional) <input name="a" [(ngModel)]="draft.address" /></label>
          </div>
          <div class="modal-actions">
            <button type="button" (click)="add()">{{ editing() ? 'Guardar cambios' : 'Agregar' }}</button>
          </div>
        </app-modal>
      }
    } @else {
      <app-loading [state]="load$" />
    }
  `,
})
export class Directory {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  load$ = new LoadState();
  private api = inject(ApiService);
  private auth = inject(AuthService);
  canEdit = computed(() => this.auth.user()?.role === 'pastor');
  churches = signal<Church[]>([]);
  church = signal<Church | null>(null);
  people = signal<DirectoryEntry[]>([]);
  private dialogs = inject(Dialogs);
  adding = signal(false);
  editing = signal<DirectoryEntry | null>(null);
  query = signal('');
  onlyActive = signal(false);
  page = signal(1);
  found = computed(() =>
    this.people().filter(
      (p) => (!this.onlyActive() || p.is_active) && matches(this.query(), p.full_name, p.document_id),
    ),
  );
  shown = computed(() => pageOf(this.found(), this.page()));
  draft = { full_name: '', document_id: '', address: '' };

  constructor() {
    this.api.churches().subscribe({
      next: (c) => {
        this.churches.set(c);
        if (c[0]) this.select(c[0].id);
        else this.load$.done();
      },
      error: (e) => this.load$.failed.set(e.status),
    });
  }
  private peopleRequest?: Subscription;
  select(id: string) {
    this.church.set(this.churches().find((c) => c.id === id) ?? null);
    this.peopleRequest?.unsubscribe();
    this.peopleRequest = this.api
      .directory(id)
      .pipe(this.load$.track())
      .subscribe({ next: (p) => this.people.set(p), error: () => undefined });
  }
  add() {
    const church = this.church();
    if (!church) return;
    const problems = only({
      n: tooShort(this.draft.full_name, 2) && 'Escribe el nombre completo.',
      d: tooShort(this.draft.document_id, 3) && 'Escribe la cédula.',
    });
    if (!showProblems(this.host.nativeElement, problems)) return;
    const current = this.editing();
    const body = { ...this.draft, address: this.draft.address || null };
    const request = current
      ? this.api.updatePerson(church.id, current.id, { ...body, is_active: current.is_active })
      : this.api.addPerson(church.id, body);
    request.subscribe({
      next: () => {
        this.close();
        this.dialogs.success(current ? 'Cambios guardados.' : 'Persona agregada.');
        this.select(church.id);
      },
      error: (e) =>
        this.dialogs.error(
          e.status === 409 ? 'Esa cédula ya está en el directorio.' : 'No se pudo guardar. Revisa nombre y cédula.',
        ),
    });
  }
  exportList() {
    const church = this.church();
    if (!church) return;
    this.api.exportDirectory(church.id).subscribe({
      next: (blob) => {
        saveFile(blob, `directorio-${church.name}.xlsx`);
      },
      error: () => this.dialogs.error('No se pudo descargar el directorio.'),
    });
  }
  edit(p: DirectoryEntry) {
    this.draft = { full_name: p.full_name, document_id: p.document_id, address: p.address ?? '' };
    this.editing.set(p);
    this.adding.set(true);
  }
  close() {
    this.draft = { full_name: '', document_id: '', address: '' };
    this.editing.set(null);
    this.adding.set(false);
  }
  async erase(p: DirectoryEntry) {
    const church = this.church();
    if (!church) return;
    const yes = await this.dialogs.confirm({
      title: 'Suprimir del directorio',
      message: `Se borrarán los datos de ${p.full_name} del directorio. Los informes ya hechos conservan lo que dicen.`,
      confirmLabel: 'Suprimir',
      danger: true,
    });
    if (!yes) return;
    this.api.deletePerson(church.id, p.id).subscribe({
      next: () => {
        this.dialogs.success('Persona suprimida del directorio.');
        this.select(church.id);
      },
      error: () => this.dialogs.error('No se pudo suprimir. Revisa tu conexión.'),
    });
  }
  toggle(p: DirectoryEntry) {
    const church = this.church();
    if (!church) return;
    this.api
      .updatePerson(church.id, p.id, {
        full_name: p.full_name,
        document_id: p.document_id,
        address: p.address,
        is_active: !p.is_active,
      })
      .subscribe({
        next: () => this.select(church.id),
        error: () => {
          this.dialogs.error('No se pudo completar. Revisa tu conexión.');
          this.select(church.id); // puts the switch back
        },
      });
  }
}
