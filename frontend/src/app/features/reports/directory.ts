import { only, showProblems, tooShort } from '../../shared/form-check';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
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
      <button data-tour="add-person" type="button" (click)="adding.set(true)">
        <app-icon name="plus" /> Agregar persona
      </button>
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
      <p class="hint">Las personas de este directorio solo son visibles para esta iglesia (Ley 1581 de 2012).</p>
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
          </tr>
        </thead>
        <tbody>
          @for (p of shown(); track p.id) {
            <tr>
              <td data-label="Nombre">{{ p.full_name }}</td>
              <td data-label="Cédula">{{ p.document_id }}</td>
              <td data-label="Dirección">{{ p.address }}</td>
              <td data-label="Activo"><input type="checkbox" [checked]="p.is_active" (change)="toggle(p)" /></td>
            </tr>
          } @empty {
            <tr>
              <td colspan="4">No hay personas para mostrar.</td>
            </tr>
          }
        </tbody>
      </table>
      <app-pager [total]="found().length" [(page)]="page" />
      @if (adding()) {
        <app-modal heading="Agregar persona" (closed)="adding.set(false)">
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
          <div class="modal-actions"><button type="button" (click)="add()">Agregar</button></div>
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
  churches = signal<Church[]>([]);
  church = signal<Church | null>(null);
  people = signal<DirectoryEntry[]>([]);
  private dialogs = inject(Dialogs);
  adding = signal(false);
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
    this.api.churches().subscribe((c) => {
      this.churches.set(c);
      if (c[0]) this.select(c[0].id);
      else this.load$.done();
    });
  }
  select(id: string) {
    this.church.set(this.churches().find((c) => c.id === id) ?? null);
    this.api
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
    this.api.addPerson(church.id, { ...this.draft, address: this.draft.address || null }).subscribe({
      next: () => {
        this.draft = { full_name: '', document_id: '', address: '' };
        this.adding.set(false);
        this.dialogs.success('Persona agregada.');
        this.select(church.id);
      },
      error: (e) =>
        this.dialogs.error(
          e.status === 409 ? 'Esa cédula ya está en el directorio.' : 'No se pudo agregar. Revisa nombre y cédula.',
        ),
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
      .subscribe(() => this.select(church.id));
  }
}
