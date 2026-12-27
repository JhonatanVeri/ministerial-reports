import { Problems, isEmail, isPhone, only, showProblems, tooShort } from '../../shared/form-check';
import { Component, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Account, Church, LoginImage, Zone, ZonePastor } from '../../core/models';
import { PendingService } from '../../core/pending';
import { BlurUp } from '../../shared/blur-up';
import { Dialogs, Modal } from '../../shared/dialogs';
import { injectCrossfade } from '../../shared/motion';
import { Icon } from '../../shared/icon';
import { PageHeader, Pager, matches, pageOf } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';

/** Admin: zones and zonal pastors. Zonal: churches and their pastors. */
@Component({
  selector: 'app-administration',
  imports: [Loading, FormsModule, Icon, Modal, PageHeader, Pager, BlurUp],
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
          <button type="button" role="tab" [attr.aria-selected]="tab() === t.id" (click)="fade(() => tab.set(t.id))">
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
                <app-icon name="home" />
                <span class="grow">
                  {{ z.name }}
                  @if (z.is_active === false) {
                    <span class="pill" data-s="draft">Inactiva</span>
                  }
                  <small class="hint"
                    >Pastor zonal: {{ z.zonal_name ?? 'sin asignar'
                    }}{{ z.zonal_until ? ' · hasta ' + z.zonal_until : '' }}</small
                  >
                </span>
                <span class="row-actions" [class.open]="menu() === z.id">
                  <button
                    type="button"
                    class="secondary more-btn"
                    [attr.aria-expanded]="menu() === z.id"
                    (click)="toggleMenu(z.id)"
                  >
                    ⋯ Acciones
                  </button>
                  <button type="button" class="secondary" (click)="openEdit('zone', z.id, z.name)">
                    <app-icon name="edit" /> Cambiar nombre
                  </button>
                  @if (z.is_active === false) {
                    <button type="button" class="secondary" (click)="setZoneActive(z, true)">Reactivar</button>
                  } @else {
                    <button type="button" class="secondary" (click)="openDrive(z)">
                      <app-icon name="file" /> Google Drive
                    </button>
                    <button type="button" class="secondary" (click)="openZonal(z)">
                      <app-icon name="users" /> Cambiar pastor zonal
                    </button>
                    @if (z.zonal_name) {
                      <button type="button" class="secondary" (click)="endZonal(z)">Terminar periodo</button>
                    }
                    <button type="button" class="danger" (click)="setZoneActive(z, false)">Desactivar</button>
                  }
                </span>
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
            <p class="hint zone-line">
              <span
                >Zona: <b>{{ z.name }}</b></span
              >
              <button type="button" class="secondary" (click)="openEdit('zone', z.id, z.name)">
                <app-icon name="edit" /> Cambiar nombre
              </button>
            </p>
          }
          <ul class="items">
            @for (c of churches(); track c.id) {
              <li>
                <app-icon name="home" />
                <span class="grow">
                  {{ c.name }}{{ c.place ? ' · ' + c.place : '' }}
                  @if (c.is_active === false) {
                    <span class="pill" data-s="draft">Inactiva</span>
                  } @else {
                    <small class="hint">Pastor: {{ pastorOf(c.name) }}</small>
                  }
                </span>
                <span class="row-actions" [class.open]="menu() === c.id">
                  <button
                    type="button"
                    class="secondary more-btn"
                    [attr.aria-expanded]="menu() === c.id"
                    (click)="toggleMenu(c.id)"
                  >
                    ⋯ Acciones
                  </button>
                  <button type="button" class="secondary" (click)="openEdit('church', c.id, c.name, c.place)">
                    <app-icon name="edit" /> Editar
                  </button>
                  @if (c.is_active === false) {
                    <button type="button" class="secondary" (click)="setChurchActive(c, true)">Reactivar</button>
                  } @else {
                    <button type="button" class="secondary" (click)="openAssign(c)">
                      <app-icon name="users" /> Cambiar pastor
                    </button>
                    <button type="button" class="danger" (click)="setChurchActive(c, false)">Desactivar</button>
                  }
                </span>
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
          <label class="switch-cell">
            <input
              type="checkbox"
              class="switch"
              name="inactive"
              [ngModel]="showInactive()"
              (ngModelChange)="toggleInactive($event)"
            />
            Ver desactivados
          </label>
        </div>
        <table class="cards">
          <thead>
            <tr>
              <th>Pastor</th>
              <th>Iglesia</th>
              <th>Correo</th>
              <th>Teléfono</th>
              <th><span class="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody>
            @for (p of shownPastors(); track $index) {
              <tr>
                <td data-label="Pastor">{{ p.full_name }}</td>
                <td data-label="Iglesia">
                  {{ p.church_name || 'Sin iglesia' }}{{ p.kind === 'caretaker' ? ' (encargado)' : '' }}
                </td>
                <td data-label="Correo">{{ p.email }}</td>
                <td data-label="Teléfono">{{ p.phone }}</td>
                <td>
                  @if (!p.is_active) {
                    <span class="pill" data-s="draft">Desactivado</span>
                  } @else if (!p.pending_invitation) {
                    <span class="pill" data-s="received">Activo</span>
                  }
                  <span class="row-actions" [class.open]="menu() === p.user_id">
                    <button
                      type="button"
                      class="secondary more-btn"
                      [attr.aria-expanded]="menu() === p.user_id"
                      (click)="toggleMenu(p.user_id)"
                    >
                      ⋯ Acciones
                    </button>
                    @if (!p.is_active) {
                      <button type="button" class="secondary" (click)="reactivate(p.user_id, p.full_name)">
                        Reactivar
                      </button>
                    } @else {
                      @if (p.pending_invitation) {
                        <button type="button" class="secondary" (click)="resend(p.user_id)">
                          <app-icon name="send" /> Reenviar invitación
                        </button>
                      }
                      <button type="button" class="secondary" (click)="openPerson(p.user_id, p, !p.pending_invitation)">
                        <app-icon name="edit" /> Editar
                      </button>
                      <button type="button" class="danger" (click)="deactivate(p.user_id, p.full_name)">
                        Desactivar
                      </button>
                    }
                  </span>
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
            Desbloquea cuentas, reenvía invitaciones, edita datos o desactiva y reactiva cuentas. No da acceso a ningún
            informe.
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
            <select
              name="role-filter"
              aria-label="Filtrar por rol"
              [ngModel]="roleFilter()"
              (ngModelChange)="roleFilter.set($event); page.set(1)"
            >
              <option value="">Todos los roles</option>
              <option value="zonal">Pastores zonales</option>
              <option value="pastor">Pastores</option>
              <option value="admin">Administradores</option>
            </select>
            <select
              name="state-filter"
              aria-label="Filtrar por estado"
              [ngModel]="stateFilter()"
              (ngModelChange)="stateFilter.set($event); page.set(1)"
            >
              <option value="">Todos los estados</option>
              <option value="active">Activas</option>
              <option value="pending">Invitación pendiente</option>
              <option value="locked">Bloqueadas</option>
              <option value="inactive">Desactivadas</option>
            </select>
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
                <span class="row-actions" [class.open]="menu() === a.id">
                  <button
                    type="button"
                    class="secondary more-btn"
                    [attr.aria-expanded]="menu() === a.id"
                    (click)="toggleMenu(a.id)"
                  >
                    ⋯ Acciones
                  </button>
                  @if (a.is_locked) {
                    <button type="button" (click)="unlock(a.id)">Desbloquear</button>
                  }
                  @if (a.is_active && a.pending_invitation) {
                    <button type="button" class="secondary" (click)="resend(a.id)">
                      <app-icon name="send" /> Reenviar invitación
                    </button>
                  }
                  @if (a.role !== 'admin') {
                    <button type="button" class="secondary" (click)="openPerson(a.id, a, !a.pending_invitation)">
                      <app-icon name="edit" /> Editar
                    </button>
                    @if (a.is_active) {
                      <button type="button" class="danger" (click)="deactivate(a.id, a.full_name)">Desactivar</button>
                    } @else {
                      <button type="button" class="secondary" (click)="reactivate(a.id, a.full_name)">Reactivar</button>
                    }
                  }
                </span>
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
            Fondo y galería de la pantalla de ingreso (hasta 12 imágenes). En el ingreso se muestran 4 a la vez y van
            rotando; si hay menos de 4, los espacios libres usan imágenes predeterminadas. Acepta JPG, PNG o WebP y se
            ajustan solas de tamaño.
          </p>
          <h3>Fondo</h3>
          @if (background(); as b) {
            <div class="thumb wide">
              <img appBlurUp [src]="b.url" alt="Fondo actual" />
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
                <img appBlurUp [src]="g.url" alt="Imagen de la galería" />
                <div class="thumb-actions">
                  <button
                    type="button"
                    class="secondary"
                    aria-label="Mover a la izquierda"
                    [disabled]="$first"
                    (click)="moveImage(g, -1)"
                  >
                    ←
                  </button>
                  <button
                    type="button"
                    class="secondary"
                    aria-label="Mover a la derecha"
                    [disabled]="$last"
                    (click)="moveImage(g, 1)"
                  >
                    →
                  </button>
                  <label class="file"
                    >Reemplazar
                    <input
                      type="file"
                      name="replace"
                      accept="image/jpeg,image/png,image/webp"
                      (change)="replaceImage($event, g.id)"
                  /></label>
                  <button type="button" class="danger" (click)="removeImage(g.id)">Quitar</button>
                </div>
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
                @for (z of activeZones(); track z.id) {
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
      @if (dialog() === 'drive') {
        <app-modal [heading]="'Google Drive de ' + driveZone.name" (closed)="dialog.set(null)">
          <p>
            Estado:
            <strong>{{
              drive()?.configured ? 'conectado (carpeta ' + drive()?.folder_id + ')' : 'sin conectar'
            }}</strong>
          </p>
          <p class="hint">
            Aquí se guardan los comprobantes de más de 90 días y las copias de seguridad. Usa una cuenta del distrito,
            no una personal: quien sea dueño de esa cuenta podrá abrir esos archivos.
          </p>
          <details>
            <summary>Cómo obtener el token y la carpeta</summary>
            <ol class="hint">
              <li>Abre la guía de despliegue del proyecto, sección «Google Drive archive».</li>
              <li>Con el cliente OAuth del proyecto, crea la carpeta y genera el token en el OAuth Playground.</li>
              <li>Copia el token y el ID de la carpeta y pégalos aquí. No los compartas por chat.</li>
            </ol>
          </details>
          <label
            >Token de actualización de Google <b class="req" aria-hidden="true">*</b>
            <input required name="dtoken" type="password" autocomplete="off" [(ngModel)]="driveForm.token"
          /></label>
          <label
            >ID de la carpeta de Drive <b class="req" aria-hidden="true">*</b>
            <input required name="dfolder" [(ngModel)]="driveForm.folder"
          /></label>
          <div class="modal-actions"><button type="button" (click)="saveDrive()">Conectar Drive</button></div>
        </app-modal>
      }
      @if (dialog() === 'zonalPick') {
        <app-modal [heading]="'Pastor zonal de ' + zoneAssign.zone_name" (closed)="dialog.set(null)">
          <p class="hint">
            El pastor zonal actual deja la zona desde hoy. ¿Es una persona nueva? Primero invítala con «Invitar pastor
            zonal».
          </p>
          <label
            >Pastor zonal <b class="req" aria-hidden="true">*</b>
            <select required name="zuser" [(ngModel)]="zoneAssign.user_id">
              @for (a of zonalCandidates(); track a.id) {
                <option [value]="a.id">{{ a.full_name }} · {{ a.email }}</option>
              } @empty {
                <option value="">No hay otras cuentas de pastor zonal</option>
              }
            </select>
          </label>
          <div class="modal-actions"><button type="button" (click)="saveZonal()">Asignar</button></div>
        </app-modal>
      }
      @if (dialog() === 'person') {
        <app-modal heading="Editar datos" (closed)="dialog.set(null)">
          <p class="hint">Los campos con <b class="req">*</b> son obligatorios.</p>
          <div class="form">
            <label
              >Nombre completo <b class="req" aria-hidden="true">*</b>
              <input required name="un" [(ngModel)]="person.full_name"
            /></label>
            <label
              >Correo <b class="req" aria-hidden="true">*</b>
              <input required name="ue" type="email" [disabled]="!person.emailOpen" [(ngModel)]="person.email"
            /></label>
            @if (!person.emailOpen) {
              <p class="hint">El correo de una cuenta que ya se usa solo lo cambia el administrador.</p>
            }
            <label>Teléfono <input name="up" [(ngModel)]="person.phone" /></label>
          </div>
          <div class="modal-actions"><button type="button" (click)="savePerson()">Guardar cambios</button></div>
        </app-modal>
      }
      @if (dialog() === 'assign') {
        <app-modal [heading]="'Cambiar pastor de ' + assign.church_name" (closed)="dialog.set(null)">
          <p class="hint">
            Quien sirve hoy en esta iglesia dejará el cargo. ¿Es un pastor nuevo? Invítalo con «Invitar pastor».
          </p>
          <div class="form">
            <label
              >Pastor <b class="req" aria-hidden="true">*</b>
              <select required name="auser" [(ngModel)]="assign.user_id">
                @for (c of candidates(); track c.user_id) {
                  <option [value]="c.user_id">{{ c.full_name }} · {{ c.church_name || 'sin iglesia' }}</option>
                } @empty {
                  <option value="">No hay otros pastores en tu zona</option>
                }
              </select>
            </label>
            <label
              >Cargo
              <select name="akind" [(ngModel)]="assign.kind">
                <option value="titular">Titular</option>
                <option value="caretaker">Encargado (mientras llega un titular)</option>
              </select>
            </label>
          </div>
          <div class="modal-actions"><button type="button" (click)="saveAssign()">Asignar pastor</button></div>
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
            que llegó a la iglesia (si lo dejas vacío, hoy): solo puede abrir informes desde ese mes.
          </p>
          <div class="form">
            <label
              >Iglesia <b class="req" aria-hidden="true">*</b>
              <select required name="pchurch" [(ngModel)]="pastor.church_id">
                @for (c of activeChurches(); track c.id) {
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
  protected fade = injectCrossfade();
  private pending = inject(PendingService);
  dialog = signal<'zone' | 'zonal' | 'church' | 'pastor' | 'person' | 'assign' | 'zonalPick' | 'drive' | null>(null);
  tabs = computed(() => [
    ...(this.isAdmin()
      ? [
          { id: 'zones', label: 'Zonas' },
          { id: 'accounts', label: 'Cuentas' },
          { id: 'images', label: 'Imágenes del ingreso' },
        ]
      : [
          { id: 'churches', label: 'Iglesias' },
          { id: 'pastors', label: 'Pastores' },
        ]),
  ]);
  tab = signal(this.auth.user()?.role === 'admin' ? 'zones' : 'churches');
  summary = computed(() => (this.isAdmin() ? 'Zonas, pastores zonales y cuentas' : 'Iglesias y pastores de tu zona'));
  query = signal('');
  page = signal(1);
  /** Phone only: the row whose actions are unfolded. */
  menu = signal<string | null>(null);
  toggleMenu(key: string) {
    this.menu.update((open) => (open === key ? null : key));
  }
  roleFilter = signal('');
  stateFilter = signal('');
  foundAccounts = computed(() =>
    this.accounts().filter((a) => {
      const state = this.stateFilter();
      const stateOk =
        !state ||
        (state === 'inactive' && !a.is_active) ||
        (state === 'active' && a.is_active) ||
        (state === 'pending' && a.is_active && a.pending_invitation) ||
        (state === 'locked' && a.is_locked);
      return (
        (!this.roleFilter() || a.role === this.roleFilter()) && stateOk && matches(this.query(), a.full_name, a.email)
      );
    }),
  );
  activeZones = computed(() => this.zones().filter((z) => z.is_active !== false));
  /** Active zonal accounts that can take a zone (the current one is left out). */
  zonalCandidates = computed(() =>
    this.accounts().filter((a) => a.role === 'zonal' && a.is_active && a.id !== this.zoneAssign.current),
  );
  zoneAssign = { zone_id: '', zone_name: '', user_id: '', current: '' };
  shownAccounts = computed(() => pageOf(this.foundAccounts(), this.page()));
  roleLabel = (r: string) => ({ admin: 'Administrador', zonal: 'Pastor zonal', pastor: 'Pastor' })[r] ?? r;
  zoneName = '';
  zonal = { zone_id: '', full_name: '', email: '', phone: '', expected_end_date: '' };
  church = { name: '', place: '' };
  pastor = { church_id: '', kind: 'titular', full_name: '', email: '', phone: '', start_date: '' };

  pastors = signal<ZonePastor[]>([]);
  showInactive = signal(false);
  activeChurches = computed(() => this.churches().filter((c) => c.is_active !== false));
  person = { id: '', full_name: '', email: '', phone: '', emailOpen: false };
  assign = { church_id: '', church_name: '', user_id: '', kind: 'titular' };
  /** Active pastors of the zone that can take a church (each person once). */
  candidates = computed(() => {
    const seen = new Set<string>();
    return this.pastors().filter((p) => {
      const free = p.is_active && p.church_name !== this.assign.church_name && !seen.has(p.user_id);
      if (free) seen.add(p.user_id);
      return free;
    });
  });
  pastorOf(church: string): string {
    const here = this.pastors().filter((p) => p.church_name === church);
    return (here.find((p) => p.kind === 'titular') ?? here[0])?.full_name ?? 'sin asignar';
  }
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

  async deactivate(id: string, name: string) {
    const yes = await this.dialogs.confirm({
      title: 'Desactivar cuenta',
      message: `${name} no podrá entrar y dejará su iglesia o zona. Los informes se conservan. Se puede reactivar después, pero habrá que asignarlo de nuevo a una iglesia.`,
      confirmLabel: 'Desactivar',
      danger: true,
    });
    if (!yes) return;
    this.api.deactivateUser(id).subscribe({
      next: () => {
        this.done('Cuenta desactivada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo desactivar la cuenta.'),
    });
  }

  reactivate(id: string, name: string) {
    this.api.reactivateUser(id).subscribe({
      next: () => {
        this.done(`${name} está activo de nuevo. Asígnalo a una iglesia si hace falta.`);
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo reactivar la cuenta.'),
    });
  }
  toggleInactive(on: boolean) {
    this.showInactive.set(on);
    this.page.set(1);
    this.load();
  }
  async setChurchActive(church: Church, active: boolean) {
    if (!active) {
      const yes = await this.dialogs.confirm({
        title: 'Desactivar iglesia',
        message: `${church.name} dejará de aparecer en las listas y su pastor quedará sin iglesia. Los informes y datos se conservan, y se puede reactivar.`,
        confirmLabel: 'Desactivar',
        danger: true,
      });
      if (!yes) return;
    }
    this.api.editChurch(church.id, church.name, church.place ?? '', active).subscribe({
      next: () => {
        this.done(active ? 'Iglesia reactivada.' : 'Iglesia desactivada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo cambiar el estado de la iglesia.'),
    });
  }
  async setZoneActive(zone: Zone, active: boolean) {
    if (!active) {
      const yes = await this.dialogs.confirm({
        title: 'Desactivar zona',
        message: `${zone.name} dejará de aceptar iglesias y pastores nuevos. Solo se puede si no tiene iglesias activas. Sus datos se conservan y se puede reactivar.`,
        confirmLabel: 'Desactivar',
        danger: true,
      });
      if (!yes) return;
    }
    const request = active ? this.api.reactivateZone(zone.id) : this.api.deactivateZone(zone.id);
    request.subscribe({
      next: () => {
        this.done(active ? 'Zona reactivada.' : 'Zona desactivada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo cambiar el estado de la zona. Desactiva primero sus iglesias.'),
    });
  }
  async endZonal(zone: Zone) {
    const yes = await this.dialogs.confirm({
      title: 'Terminar periodo',
      message: `${zone.zonal_name} dejará de ser pastor zonal de ${zone.name} desde hoy. La zona queda sin pastor zonal hasta que asignes otro.`,
      confirmLabel: 'Terminar periodo',
      danger: true,
    });
    if (!yes) return;
    this.api.endZonal(zone.id).subscribe({
      next: () => {
        this.done('Periodo terminado.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo terminar el periodo.'),
    });
  }
  driveZone: Zone = { id: '', name: '' } as Zone;
  drive = signal<{ configured: boolean; folder_id: string | null } | null>(null);
  driveForm = { token: '', folder: '' };
  openDrive(zone: Zone) {
    this.driveZone = zone;
    this.driveForm = { token: '', folder: '' };
    this.drive.set(null);
    this.api.zoneDrive(zone.id).subscribe({
      next: (d) => this.drive.set(d),
      error: () => this.dialogs.error('No se pudo completar. Revisa tu conexión.'),
    });
    this.dialog.set('drive');
  }
  saveDrive() {
    const problems = only({
      dtoken: tooShort(this.driveForm.token, 10) && 'Pega el token de Google.',
      dfolder: tooShort(this.driveForm.folder, 5) && 'Pega el ID de la carpeta.',
    });
    if (!this.ready(problems)) return;
    this.api.setZoneDrive(this.driveZone.id, this.driveForm.token, this.driveForm.folder).subscribe({
      next: (d) => {
        this.drive.set(d);
        this.driveForm = { token: '', folder: '' };
        this.dialog.set(null);
        this.done('Drive conectado.');
      },
      error: (e) => this.fail(e, 'No se pudo guardar. Revisa el token y el ID de la carpeta.'),
    });
  }
  openZonal(zone: Zone) {
    this.zoneAssign = { zone_id: zone.id, zone_name: zone.name, user_id: '', current: zone.zonal_id ?? '' };
    this.zoneAssign.user_id = this.zonalCandidates()[0]?.id ?? '';
    this.dialog.set('zonalPick');
  }
  saveZonal() {
    if (!this.ready(only({ zuser: !this.zoneAssign.user_id && 'Elige el pastor zonal.' }))) return;
    this.api.assignZonal(this.zoneAssign.zone_id, this.zoneAssign.user_id).subscribe({
      next: () => {
        this.done('Pastor zonal asignado.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo asignar el pastor zonal.'),
    });
  }
  moveImage(image: LoginImage, step: number) {
    const ids = this.gallery().map((g) => g.id);
    const from = ids.indexOf(image.id);
    const to = from + step;
    if (to < 0 || to >= ids.length) return;
    [ids[from], ids[to]] = [ids[to], ids[from]];
    this.api.reorderGallery(ids).subscribe({
      next: () => this.load(),
      error: (e) => this.fail(e, 'No se pudo cambiar el orden.'),
    });
  }
  replaceImage(event: Event, id: string) {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    this.api.replaceLoginImage(id, file).subscribe({
      next: () => {
        this.done('Imagen reemplazada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo reemplazar la imagen (JPG, PNG o WebP de hasta 4 MB).'),
    });
  }
  openAssign(church: Church) {
    this.assign = { church_id: church.id, church_name: church.name, user_id: '', kind: 'titular' };
    this.assign.user_id = this.candidates()[0]?.user_id ?? '';
    this.dialog.set('assign');
  }
  saveAssign() {
    if (!this.ready(only({ auser: !this.assign.user_id && 'Elige el pastor.' }))) return;
    this.api.assignPastor(this.assign.church_id, { user_id: this.assign.user_id, kind: this.assign.kind }).subscribe({
      next: () => {
        this.done('Pastor asignado.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo asignar el pastor.'),
    });
  }
  openPerson(id: string, who: { full_name: string; email: string; phone: string }, inUse: boolean) {
    // an account already in use keeps its e-mail unless the administrator changes it
    const emailOpen = this.isAdmin() || !inUse;
    this.person = { id, full_name: who.full_name, email: who.email, phone: who.phone ?? '', emailOpen };
    this.dialog.set('person');
  }
  savePerson() {
    const p = this.person;
    const problems = only({
      un: tooShort(p.full_name, 2) && 'Escribe el nombre completo.',
      ue: !isEmail(p.email) && 'Escribe un correo válido, como nombre@gmail.com.',
      up: !!p.phone.trim() && !isPhone(p.phone) && 'El teléfono solo lleva números (mínimo 7).',
    });
    if (!this.ready(problems)) return;
    this.api.editUser(p.id, { full_name: p.full_name, phone: p.phone, email: p.email }).subscribe({
      next: () => {
        this.done('Datos guardados.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudieron guardar los datos.'),
    });
  }

  private load() {
    const error = () => this.dialogs.error('No se pudo cargar todo. Revisa tu conexión y recarga la página.');
    if (this.isAdmin()) this.api.loginImages().subscribe({ next: (i) => this.images.set(i), error });
    if (!this.isAdmin()) {
      this.api.zones().subscribe({
        next: (z) => {
          if (z[0])
            this.api.zonePastors(z[0].id, this.showInactive()).subscribe({ next: (p) => this.pastors.set(p), error });
        },
        error,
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
    if (this.isAdmin()) this.api.accounts().subscribe({ next: (a) => this.accounts.set(a), error });
    else
      this.api.churches(true).subscribe({
        next: (c) => {
          this.churches.set(c);
          this.pastor.church_id ||= c.find((x) => x.is_active !== false)?.id ?? '';
        },
        error,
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
      next: (u) => {
        this.done(
          u?.invitation_sent === false
            ? 'La cuenta se creó, pero el correo no salió: usa «Reenviar invitación».'
            : 'Invitación enviada al pastor zonal.',
        );
        this.zonal = { ...z, full_name: '', email: '', phone: '' };
        this.load();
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
      next: (u) => {
        this.done(
          u?.invitation_sent === false
            ? 'La cuenta se creó, pero el correo no salió: usa «Reenviar invitación».'
            : 'Invitación enviada al pastor.',
        );
        this.pastor = { ...p, full_name: '', email: '', phone: '' };
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo invitar. Revisa los datos.'),
    });
  }
}
