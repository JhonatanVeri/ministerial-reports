import { Problems, isEmail, isPhone, only, showProblems, tooShort } from '../../shared/form-check';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Account, Church, LoginImage, Zone, ZonePastor } from '../../core/models';
import { PendingService } from '../../core/pending';
import { Dialogs, Modal } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, matches, pageOf } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';

/** Admin: zones and zonal pastors. Zonal: churches and their pastors. */
@Component({
  selector: 'app-administration',
  imports: [Loading, FormsModule, Icon, Modal, PageHeader, Pager],
  template: `
    <app-page-header icon="settings" heading="Administración" [subtitle]="summary()">
      @if (tab() === 'zones') {
        <button data-tour="new-zone" type="button" (click)="open('zone')"><app-icon name="plus" /> Nueva zona</button>
        <button data-tour="invite-zonal" type="button" class="secondary" (click)="open('zonal')">
          <app-icon name="user" /> Invitar pastor zonal
        </button>
      }
      @if (tab() === 'churches') {
        <button data-tour="new-church" type="button" (click)="open('church')">
          <app-icon name="plus" /> Nueva iglesia
        </button>
        <button data-tour="invite-pastor" type="button" class="secondary" (click)="open('pastor')">
          <app-icon name="user" /> Invitar pastor
        </button>
      }
    </app-page-header>
    @if (load$.ready()) {
      <div data-tour="tabs" class="tabs" role="tablist">
        @for (t of tabs(); track t.id) {
          <button type="button" role="tab" [attr.aria-selected]="tab() === t.id" (click)="tab.set(t.id)">
            {{ t.label }}
          </button>
        }
      </div>

      @if (tab() === 'zones') {
        <section class="card">
          <h2>Zonas</h2>
          <ul class="items">
            @for (z of zones(); track z.id) {
              <li>
                <app-icon name="home" /> <span class="grow">{{ z.name }}</span>
                <button type="button" class="secondary" (click)="openEdit('zone', z.id, z.name)">
                  <app-icon name="edit" /> Cambiar nombre
                </button>
              </li>
            } @empty {
              <li>Aún no hay zonas.</li>
            }
          </ul>
        </section>
      }
      @if (tab() === 'churches') {
        <section class="card">
          <h2>Iglesias</h2>
          @if (!isAdmin() && zones()[0]; as z) {
            <p class="hint">
              Zona: <b>{{ z.name }}</b>
              <button type="button" class="secondary" (click)="openEdit('zone', z.id, z.name)">
                <app-icon name="edit" /> Cambiar nombre
              </button>
            </p>
          }
          <ul class="items">
            @for (c of churches(); track c.id) {
              <li>
                <app-icon name="home" />
                <span class="grow">{{ c.name }}{{ c.place ? ' · ' + c.place : '' }}</span>
                <button type="button" class="secondary" (click)="openEdit('church', c.id, c.name, c.place)">
                  <app-icon name="edit" /> Editar
                </button>
              </li>
            } @empty {
              <li>Aún no hay iglesias.</li>
            }
          </ul>
        </section>
      }
      @if (tab() === 'pastors') {
        <div class="toolbar">
          <input
            type="search"
            name="pastor-search"
            aria-label="Buscar pastor"
            placeholder="Buscar por nombre, correo o iglesia"
            [ngModel]="query()"
            (ngModelChange)="query.set($event); page.set(1)"
          />
        </div>
        <table class="cards">
          <thead>
            <tr>
              <th>Pastor</th>
              <th>Iglesia</th>
              <th>Correo</th>
              <th>Teléfono</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            @for (p of shownPastors(); track $index) {
              <tr>
                <td data-label="Pastor">{{ p.full_name }}</td>
                <td data-label="Iglesia">{{ p.church_name }}{{ p.kind === 'caretaker' ? ' (encargado)' : '' }}</td>
                <td data-label="Correo">{{ p.email }}</td>
                <td data-label="Teléfono">{{ p.phone }}</td>
                <td>
                  @if (p.pending_invitation) {
                    <button type="button" class="secondary" (click)="resend(p.user_id)">
                      <app-icon name="send" /> Reenviar invitación
                    </button>
                  } @else {
                    <span class="pill" data-s="received">Activo</span>
                  }
                </td>
              </tr>
            } @empty {
              <tr>
                <td colspan="5">No hay pastores para mostrar.</td>
              </tr>
            }
          </tbody>
        </table>
        <app-pager [total]="foundPastors().length" [(page)]="page" />
      }
      @if (tab() === 'accounts') {
        <section class="card">
          <h2>Soporte de cuentas</h2>
          <p class="hint">
            Desbloquea, restablece la doble autenticación, reenvía invitaciones o desactiva cuentas. No da acceso a
            ningún reporte.
          </p>
          <div class="toolbar">
            <input
              type="search"
              name="account-search"
              aria-label="Buscar cuenta"
              placeholder="Buscar por nombre o correo"
              [ngModel]="query()"
              (ngModelChange)="query.set($event); page.set(1)"
            />
          </div>
          <ul class="items">
            @for (a of shownAccounts(); track a.id) {
              <li>
                <span class="grow">
                  <strong>{{ a.full_name }}</strong> · {{ a.email }} · {{ roleLabel(a.role) }}
                  @if (!a.is_active) {
                    <span class="pill" data-s="draft">Desactivada</span>
                  } @else if (a.pending_invitation) {
                    <span class="pill" data-s="submitted">Invitación pendiente</span>
                  }
                  @if (a.is_locked) {
                    <span class="pill" data-s="returned">Bloqueada</span>
                  }
                </span>
                @if (a.is_locked) {
                  <button type="button" (click)="unlock(a.id)">Desbloquear</button>
                }
                @if (a.totp_enabled) {
                  <button type="button" class="secondary" (click)="resetTwoFactor(a)">Restablecer 2FA</button>
                }
                @if (a.is_active && a.pending_invitation) {
                  <button type="button" class="secondary" (click)="resend(a.id)">
                    <app-icon name="send" /> Reenviar invitación
                  </button>
                }
                @if (a.is_active) {
                  <button type="button" class="danger" (click)="deactivate(a)">Desactivar</button>
                }
              </li>
            } @empty {
              <li>Sin resultados.</li>
            }
          </ul>
          <app-pager [total]="foundAccounts().length" [(page)]="page" />
        </section>
      }
      @if (tab() === 'images') {
        <section class="card">
          <h2 class="title-icon"><app-icon name="image" /> Imágenes del inicio de sesión</h2>
          <p class="hint">
            Fondo y galería (hasta 12; en el ingreso se muestran 4 que van rotando) que se ven en la pantalla de
            ingreso. Mientras haya menos de 4, los espacios libres muestran las imágenes predeterminadas. Acepta JPG,
            PNG o WebP; se ajustan solas de tamaño.
          </p>
          <h3>Fondo</h3>
          @if (background(); as b) {
            <div class="thumb wide">
              <img [src]="b.url" alt="Fondo actual" />
              <button type="button" class="danger" (click)="removeImage(b.id)">Quitar</button>
            </div>
          }
          <label class="file"
            >{{ background() ? 'Reemplazar fondo' : 'Subir fondo' }}
            <input
              type="file"
              name="bg"
              accept="image/jpeg,image/png,image/webp"
              (change)="pickImage($event, 'background')"
          /></label>
          <h3>Galería ({{ gallery().length }}/12)</h3>
          <div class="thumbs">
            @for (g of gallery(); track g.id) {
              <div class="thumb">
                <img [src]="g.url" alt="Imagen de la galería" />
                <button type="button" class="danger" (click)="removeImage(g.id)">Quitar</button>
              </div>
            }
          </div>
          @if (gallery().length < 12) {
            <label class="file"
              >Añadir a la galería
              <input
                type="file"
                name="gallery"
                accept="image/jpeg,image/png,image/webp"
                (change)="pickImage($event, 'gallery')"
            /></label>
          }
        </section>
      }

      @if (dialog() === 'zone') {
        <app-modal [heading]="editId ? 'Cambiar nombre de la zona' : 'Nueva zona'" (closed)="dialog.set(null)">
          <p class="hint">Los campos con <b class="req">*</b> son obligatorios.</p>
          <label
            >Nombre <b class="req" aria-hidden="true">*</b>
            <input required name="zname" placeholder="Nombre de la zona" [(ngModel)]="zoneName"
          /></label>
          <div class="modal-actions">
            <button type="button" (click)="createZone()">{{ editId ? 'Guardar nombre' : 'Crear zona' }}</button>
          </div>
        </app-modal>
      }
      @if (dialog() === 'zonal') {
        <app-modal heading="Invitar pastor zonal" (closed)="dialog.set(null)">
          <p class="hint">Los campos con <b class="req">*</b> son obligatorios.</p>
          <p class="hint">Recibirá un correo con el enlace para crear su contraseña.</p>
          <div class="form">
            <label
              >Zona <b class="req" aria-hidden="true">*</b>
              <select required name="zid" [(ngModel)]="zonal.zone_id">
                @for (z of zones(); track z.id) {
                  <option [value]="z.id">{{ z.name }}</option>
                }
              </select>
            </label>
            <label
              >Nombre completo <b class="req" aria-hidden="true">*</b>
              <input required name="zn" [(ngModel)]="zonal.full_name"
            /></label>
            <label
              >Correo <b class="req" aria-hidden="true">*</b>
              <input required name="ze" type="email" [(ngModel)]="zonal.email"
            /></label>
            <label>Teléfono <input name="zp" [(ngModel)]="zonal.phone" /></label>
            <label
              >Fin estimado del periodo <input name="zend" type="date" [(ngModel)]="zonal.expected_end_date"
            /></label>
          </div>
          <div class="modal-actions"><button type="button" (click)="inviteZonal()">Invitar</button></div>
        </app-modal>
      }
      @if (dialog() === 'church') {
        <app-modal [heading]="editId ? 'Editar iglesia' : 'Nueva iglesia'" (closed)="dialog.set(null)">
          <p class="hint">Los campos con <b class="req">*</b> son obligatorios.</p>
          <div class="form">
            <label
              >Nombre <b class="req" aria-hidden="true">*</b>
              <input required name="cname" placeholder="Nombre de la iglesia" [(ngModel)]="church.name"
            /></label>
            <label>Lugar <input name="cplace" [(ngModel)]="church.place" /></label>
          </div>
          <div class="modal-actions">
            <button type="button" (click)="createChurch()">{{ editId ? 'Guardar cambios' : 'Crear iglesia' }}</button>
          </div>
        </app-modal>
      }
      @if (dialog() === 'pastor') {
        <app-modal heading="Invitar pastor" (closed)="dialog.set(null)">
          <p class="hint">Los campos con <b class="req">*</b> son obligatorios.</p>
          <p class="hint">
            Cada pastor usa su propio correo. El titular es uno por iglesia; el encargado es temporal. "Desde" es el día
            que llegó a la iglesia (si lo dejas vacío, hoy): solo puede abrir reportes desde ese mes.
          </p>
          <div class="form">
            <label
              >Iglesia <b class="req" aria-hidden="true">*</b>
              <select required name="pchurch" [(ngModel)]="pastor.church_id">
                @for (c of churches(); track c.id) {
                  <option [value]="c.id">{{ c.name }}</option>
                }
              </select>
            </label>
            <label
              >Tipo
              <select name="pkind" [(ngModel)]="pastor.kind">
                <option value="titular">Titular</option>
                <option value="caretaker">Encargado</option>
              </select>
            </label>
            <label
              >Nombre completo <b class="req" aria-hidden="true">*</b>
              <input required name="pn" [(ngModel)]="pastor.full_name"
            /></label>
            <label
              >Correo <b class="req" aria-hidden="true">*</b>
              <input required name="pe" type="email" [(ngModel)]="pastor.email"
            /></label>
            <label>Teléfono <input name="pp" [(ngModel)]="pastor.phone" /></label>
            <label>Desde <input name="ps" type="date" [(ngModel)]="pastor.start_date" /></label>
          </div>
          <div class="modal-actions"><button type="button" (click)="invitePastor()">Invitar</button></div>
        </app-modal>
      }
    } @else {
      <app-loading [state]="load$" />
    }
  `,
})
export class Administration {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  load$ = new LoadState();
  private api = inject(ApiService);
  private auth = inject(AuthService);
  isAdmin = computed(() => this.auth.user()?.role === 'admin');
  zones = signal<Zone[]>([]);
  churches = signal<Church[]>([]);
  accounts = signal<Account[]>([]);
  images = signal<LoginImage[]>([]);
  background = computed(() => this.images().find((i) => i.slot === 'background') ?? null);
  gallery = computed(() => this.images().filter((i) => i.slot === 'gallery'));
  private dialogs = inject(Dialogs);
  private pending = inject(PendingService);
  dialog = signal<'zone' | 'zonal' | 'church' | 'pastor' | null>(null);
  tabs = computed(() => [
    ...(this.isAdmin()
      ? [
          { id: 'zones', label: 'Zonas' },
          { id: 'accounts', label: 'Cuentas' },
        ]
      : [
          { id: 'churches', label: 'Iglesias' },
          { id: 'pastors', label: 'Pastores' },
        ]),
    { id: 'images', label: 'Imágenes del ingreso' },
  ]);
  tab = signal(this.auth.user()?.role === 'admin' ? 'zones' : 'churches');
  summary = computed(() => (this.isAdmin() ? 'Zonas, pastores zonales y cuentas' : 'Iglesias y pastores de tu zona'));
  query = signal('');
  page = signal(1);
  foundAccounts = computed(() => this.accounts().filter((a) => matches(this.query(), a.full_name, a.email)));
  shownAccounts = computed(() => pageOf(this.foundAccounts(), this.page()));
  roleLabel = (r: string) => ({ admin: 'Administrador', zonal: 'Pastor zonal', pastor: 'Pastor' })[r] ?? r;
  zoneName = '';
  zonal = { zone_id: '', full_name: '', email: '', phone: '', expected_end_date: '' };
  church = { name: '', place: '' };
  pastor = { church_id: '', kind: 'titular', full_name: '', email: '', phone: '', start_date: '' };

  pastors = signal<ZonePastor[]>([]);
  foundPastors = computed(() =>
    this.pastors().filter((p) => matches(this.query(), p.full_name, p.email, p.church_name)),
  );
  shownPastors = computed(() => pageOf(this.foundPastors(), this.page()));

  constructor() {
    // the global search links here with ?tab=…&q=…
    inject(ActivatedRoute).queryParamMap.subscribe((q) => {
      const tab = q.get('tab');
      if (tab && this.tabs().some((t) => t.id === tab)) {
        this.tab.set(tab);
        this.query.set(q.get('q') ?? '');
        this.page.set(1);
      }
    });
    this.load();
  }

  resend(id: string) {
    this.api.resendInvitation(id).subscribe({
      next: () => this.done('Invitación reenviada.'),
      error: (e) => this.fail(e, 'No se pudo reenviar la invitación.'),
    });
  }

  async deactivate(account: Account) {
    const yes = await this.dialogs.confirm({
      title: 'Desactivar cuenta',
      message: `${account.full_name} no podrá volver a entrar y dejará su iglesia o zona. Los informes se conservan. Desde la aplicación no se puede volver a activar.`,
      confirmLabel: 'Desactivar',
      danger: true,
    });
    if (!yes) return;
    this.api.deactivateUser(account.id).subscribe({
      next: () => {
        this.done('Cuenta desactivada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo desactivar la cuenta.'),
    });
  }

  private load() {
    this.api.loginImages().subscribe((i) => this.images.set(i));
    if (!this.isAdmin()) {
      this.api.zones().subscribe((z) => {
        if (z[0]) this.api.zonePastors(z[0].id).subscribe((p) => this.pastors.set(p));
      });
    }
    this.api
      .zones()
      .pipe(this.load$.track())
      .subscribe({
        next: (z) => {
          this.zones.set(z);
          this.zonal.zone_id ||= z[0]?.id ?? '';
        },
        error: () => undefined,
      });
    if (this.isAdmin()) this.api.accounts().subscribe((a) => this.accounts.set(a));
    else
      this.api.churches().subscribe((c) => {
        this.churches.set(c);
        this.pastor.church_id ||= c[0]?.id ?? '';
      });
  }
  /** Id of the zone or church being edited; empty while creating a new one. */
  editId = '';
  open(which: 'zone' | 'zonal' | 'church' | 'pastor') {
    this.editId = '';
    this.zoneName = '';
    this.church = { name: '', place: '' };
    this.dialog.set(which);
  }
  openEdit(which: 'zone' | 'church', id: string, name: string, place = '') {
    this.editId = id;
    if (which === 'zone') this.zoneName = name;
    else this.church = { name, place: place ?? '' };
    this.dialog.set(which);
  }
  private done(text: string) {
    this.dialog.set(null);
    this.dialogs.success(text);
    this.pending.refresh();
  }
  private fail(e: { status: number; error?: { detail?: unknown } }, fallback: string) {
    this.dialogs.error(e.status === 409 && typeof e.error?.detail === 'string' ? e.error.detail : fallback);
  }

  pickImage(event: Event, slot: 'background' | 'gallery') {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.api.addLoginImage(slot, file).subscribe({
      next: () => {
        this.done('Imagen guardada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo subir la imagen (JPG, PNG o WebP de hasta 4 MB).'),
    });
  }

  async removeImage(id: string) {
    const yes = await this.dialogs.confirm({
      title: 'Quitar imagen',
      message: 'La imagen dejará de verse en la pantalla de ingreso.',
      confirmLabel: 'Quitar imagen',
      danger: true,
    });
    if (!yes) return;
    this.api.deleteLoginImage(id).subscribe({
      next: () => {
        this.done('Imagen eliminada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo eliminar la imagen.'),
    });
  }

  unlock(id: string) {
    this.api.unlockUser(id).subscribe({
      next: () => {
        this.done('Cuenta desbloqueada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo desbloquear la cuenta.'),
    });
  }

  async resetTwoFactor(account: Account) {
    const yes = await this.dialogs.confirm({
      title: 'Restablecer doble autenticación',
      message: `${account.full_name} tendrá que configurarla de nuevo.`,
      confirmLabel: 'Restablecer',
      danger: true,
    });
    if (!yes) return;
    this.api.resetTwoFactor(account.id).subscribe({
      next: () => {
        this.done('Doble autenticación restablecida: deberá activarla de nuevo.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo restablecer la doble autenticación.'),
    });
  }

  private ready(problems: Problems): boolean {
    return showProblems(this.host.nativeElement, problems);
  }
  createZone() {
    if (!this.ready(only({ zname: tooShort(this.zoneName, 2) && 'Escribe el nombre de la zona.' }))) return;
    const editing = this.editId;
    const request = editing ? this.api.renameZone(editing, this.zoneName) : this.api.createZone(this.zoneName);
    request.subscribe({
      next: () => {
        this.zoneName = '';
        this.done(editing ? 'Nombre de la zona actualizado.' : 'Zona creada.');
        this.load();
      },
      error: (e) => this.fail(e, editing ? 'No se pudo cambiar el nombre.' : 'No se pudo crear la zona.'),
    });
  }
  inviteZonal() {
    const z = this.zonal;
    const problems = only({
      zid: !z.zone_id && 'Elige la zona. Si no hay, créala primero.',
      zn: tooShort(z.full_name, 3) && 'Escribe el nombre completo.',
      ze: !isEmail(z.email) && 'Escribe un correo válido, como nombre@gmail.com.',
      zp: !!z.phone.trim() && !isPhone(z.phone) && 'El teléfono solo lleva números (mínimo 7).',
    });
    if (!this.ready(problems)) return;
    this.api.inviteUser({ ...z, role: 'zonal', expected_end_date: z.expected_end_date || null }).subscribe({
      next: () => {
        this.done('Invitación enviada al pastor zonal.');
        this.zonal = { ...z, full_name: '', email: '', phone: '' };
      },
      error: (e) => this.fail(e, 'No se pudo invitar. Revisa los datos.'),
    });
  }
  createChurch() {
    if (!this.ready(only({ cname: tooShort(this.church.name, 2) && 'Escribe el nombre de la iglesia.' }))) return;
    const zone = this.zones()[0];
    const editing = this.editId;
    if (!zone && !editing) {
      this.fail({ status: 0 }, 'No tienes una zona asignada.');
      return;
    }
    const request = editing
      ? this.api.editChurch(editing, this.church.name, this.church.place)
      : this.api.createChurch(zone.id, this.church.name, this.church.place);
    request.subscribe({
      next: () => {
        this.church = { name: '', place: '' };
        this.done(editing ? 'Iglesia actualizada.' : 'Iglesia creada.');
        this.load();
      },
      error: (e) => this.fail(e, editing ? 'No se pudo guardar la iglesia.' : 'No se pudo crear la iglesia.'),
    });
  }
  invitePastor() {
    const p = this.pastor;
    const problems = only({
      pchurch: !p.church_id && 'Elige la iglesia. Si no hay, créala primero.',
      pn: tooShort(p.full_name, 3) && 'Escribe el nombre completo.',
      pe: !isEmail(p.email) && 'Escribe un correo válido, como nombre@gmail.com.',
      pp: !!p.phone.trim() && !isPhone(p.phone) && 'El teléfono solo lleva números (mínimo 7).',
    });
    if (!this.ready(problems)) return;
    this.api.inviteUser({ ...p, role: 'pastor', start_date: p.start_date || null }).subscribe({
      next: () => {
        this.done('Invitación enviada al pastor.');
        this.pastor = { ...p, full_name: '', email: '', phone: '' };
      },
      error: (e) => this.fail(e, 'No se pudo invitar. Revisa los datos.'),
    });
  }
}
