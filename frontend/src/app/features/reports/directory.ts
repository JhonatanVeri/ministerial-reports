import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { Church, DirectoryEntry } from '../../core/models';

@Component({
  selector: 'app-directory',
  imports: [FormsModule],
  template: `
    <h1>Directorio de la iglesia</h1>
    <label
      >Iglesia
      <select name="church" [ngModel]="church()?.id" (ngModelChange)="select($event)">
        @for (c of churches(); track c.id) {
          <option [value]="c.id">{{ c.name }}</option>
        }
      </select>
    </label>
    <p class="hint">Las personas de este directorio solo son visibles para esta iglesia (Ley 1581 de 2012).</p>
    @if (error()) {
      <p class="error" role="alert">{{ error() }}</p>
    }
    <section class="card">
      <h2>Agregar persona</h2>
      <div class="row">
        <input name="n" placeholder="Nombre completo" [(ngModel)]="draft.full_name" />
        <input name="d" placeholder="Cédula" [(ngModel)]="draft.document_id" />
        <input name="a" placeholder="Dirección (opcional)" [(ngModel)]="draft.address" />
        <button type="button" (click)="add()">Agregar</button>
      </div>
    </section>
    <table>
      <thead>
        <tr>
          <th>Nombre</th>
          <th>Cédula</th>
          <th>Dirección</th>
          <th>Activo</th>
        </tr>
      </thead>
      <tbody>
        @for (p of people(); track p.id) {
          <tr>
            <td>{{ p.full_name }}</td>
            <td>{{ p.document_id }}</td>
            <td>{{ p.address }}</td>
            <td><input type="checkbox" [checked]="p.is_active" (change)="toggle(p)" /></td>
          </tr>
        } @empty {
          <tr>
            <td colspan="4">Aún no hay personas.</td>
          </tr>
        }
      </tbody>
    </table>
  `,
})
export class Directory {
  private api = inject(ApiService);
  churches = signal<Church[]>([]);
  church = signal<Church | null>(null);
  people = signal<DirectoryEntry[]>([]);
  error = signal('');
  draft = { full_name: '', document_id: '', address: '' };

  constructor() {
    this.api.churches().subscribe((c) => {
      this.churches.set(c);
      if (c[0]) this.select(c[0].id);
    });
  }
  select(id: string) {
    this.church.set(this.churches().find((c) => c.id === id) ?? null);
    this.api.directory(id).subscribe((p) => this.people.set(p));
  }
  add() {
    const church = this.church();
    if (!church) return;
    this.error.set('');
    this.api.addPerson(church.id, { ...this.draft, address: this.draft.address || null }).subscribe({
      next: () => {
        this.draft = { full_name: '', document_id: '', address: '' };
        this.select(church.id);
      },
      error: (e) =>
        this.error.set(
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
