import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { Account, Church, LoginImage, Zone } from '../../core/models';
import { Icon } from '../../shared/icon';

/** Admin: zones and zonal pastors. Zonal: churches and their pastors. */
@Component({
  selector: 'app-administration',
  imports: [FormsModule, Icon],
  template: `
    <h1>Administración</h1>
    @if (message()) {
      <p [class]="isError() ? 'error' : 'ok'" role="status">{{ message() }}</p>
    }

    @if (isAdmin()) {
      <section class="card">
        <h2>Zonas</h2>
        <ul>
          @for (z of zones(); track z.id) {
            <li>{{ z.name }}</li>
          }
        </ul>
        <div class="row">
          <input name="zname" placeholder="Nombre de la zona" [(ngModel)]="zoneName" />
          <button type="button" (click)="createZone()">Crear zona</button>
        </div>
      </section>
      <section class="card">
        <h2>Invitar pastor zonal</h2>
        <p class="hint">Recibirá un correo con el enlace para crear su contraseña.</p>
        <div class="row">
          <select name="zid" [(ngModel)]="zonal.zone_id">
            @for (z of zones(); track z.id) {
              <option [value]="z.id">{{ z.name }}</option>
            }
          </select>
          <input name="zn" placeholder="Nombre completo" [(ngModel)]="zonal.full_name" />
          <input name="ze" type="email" placeholder="Correo" [(ngModel)]="zonal.email" />
          <input name="zp" placeholder="Teléfono" [(ngModel)]="zonal.phone" />
          <input name="zend" type="date" title="Fin estimado del periodo" [(ngModel)]="zonal.expected_end_date" />
          <button type="button" (click)="inviteZonal()">Invitar</button>
        </div>
      </section>
      <section class="card">
        <h2>Soporte de cuentas</h2>
        <p class="hint">
          Desbloquea cuentas tras intentos fallidos o restablece la doble autenticación de quien perdió su celular. No
          da acceso a ningún reporte.
        </p>
        <ul>
          @for (a of accounts(); track a.id) {
            <li>
              {{ a.full_name }} · {{ a.email }} · {{ a.role }}
              @if (a.is_locked) {
                <strong> · bloqueada</strong>
                <button type="button" (click)="unlock(a.id)">Desbloquear</button>
              }
              @if (a.totp_enabled) {
                <button type="button" (click)="resetTwoFactor(a.id)">Restablecer 2FA</button>
              }
            </li>
          }
        </ul>
      </section>
    } @else {
      <section class="card">
        <h2>Iglesias</h2>
        <ul>
          @for (c of churches(); track c.id) {
            <li>{{ c.name }}</li>
          }
        </ul>
        <div class="row">
          <input name="cname" placeholder="Nombre de la iglesia" [(ngModel)]="church.name" />
          <input name="cplace" placeholder="Lugar" [(ngModel)]="church.place" />
          <button type="button" (click)="createChurch()">Crear iglesia</button>
        </div>
      </section>
      <section class="card">
        <h2>Invitar pastor</h2>
        <p class="hint">
          Cada pastor usa su propio correo. El titular es uno por iglesia; el encargado es temporal. "Desde" es el día
          que llegó a la iglesia (si lo dejas vacío, hoy): solo puede abrir reportes desde ese mes.
        </p>
        <div class="row">
          <select name="pchurch" [(ngModel)]="pastor.church_id">
            @for (c of churches(); track c.id) {
              <option [value]="c.id">{{ c.name }}</option>
            }
          </select>
          <select name="pkind" [(ngModel)]="pastor.kind">
            <option value="titular">Titular</option>
            <option value="caretaker">Encargado</option>
          </select>
          <input name="pn" placeholder="Nombre completo" [(ngModel)]="pastor.full_name" />
          <input name="pe" type="email" placeholder="Correo" [(ngModel)]="pastor.email" />
          <input name="pp" placeholder="Teléfono" [(ngModel)]="pastor.phone" />
          <label class="inline">Desde <input name="ps" type="date" [(ngModel)]="pastor.start_date" /></label>
          <button type="button" (click)="invitePastor()">Invitar</button>
        </div>
      </section>
    }
    <section class="card">
      <h2 class="title-icon"><app-icon name="image" /> Imágenes del inicio de sesión</h2>
      <p class="hint">
        Fondo y galería (hasta 12; en el ingreso se muestran 4 que van rotando) que se ven en la pantalla de ingreso.
        Mientras haya menos de 4, los espacios libres muestran las imágenes predeterminadas. Acepta JPG, PNG o WebP; se
        ajustan solas de tamaño.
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
  `,
})
export class Administration {
  private api = inject(ApiService);
  private auth = inject(AuthService);
  isAdmin = computed(() => this.auth.user()?.role === 'admin');
  zones = signal<Zone[]>([]);
  churches = signal<Church[]>([]);
  accounts = signal<Account[]>([]);
  images = signal<LoginImage[]>([]);
  background = computed(() => this.images().find((i) => i.slot === 'background') ?? null);
  gallery = computed(() => this.images().filter((i) => i.slot === 'gallery'));
  message = signal('');
  isError = signal(false);
  zoneName = '';
  zonal = { zone_id: '', full_name: '', email: '', phone: '', expected_end_date: '' };
  church = { name: '', place: '' };
  pastor = { church_id: '', kind: 'titular', full_name: '', email: '', phone: '', start_date: '' };

  constructor() {
    this.load();
  }

  private load() {
    this.api.loginImages().subscribe((i) => this.images.set(i));
    this.api.zones().subscribe((z) => {
      this.zones.set(z);
      this.zonal.zone_id ||= z[0]?.id ?? '';
    });
    if (this.isAdmin()) this.api.accounts().subscribe((a) => this.accounts.set(a));
    else
      this.api.churches().subscribe((c) => {
        this.churches.set(c);
        this.pastor.church_id ||= c[0]?.id ?? '';
      });
  }
  private done(text: string) {
    this.message.set(text);
    this.isError.set(false);
  }
  private fail(e: { status: number; error?: { detail?: unknown } }, fallback: string) {
    this.isError.set(true);
    this.message.set(e.status === 409 && typeof e.error?.detail === 'string' ? e.error.detail : fallback);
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
      error: (e) => this.fail(e, 'No se pudo subir la imagen (JPG, PNG o WebP de hasta 5 MB).'),
    });
  }

  removeImage(id: string) {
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

  resetTwoFactor(id: string) {
    this.api.resetTwoFactor(id).subscribe({
      next: () => {
        this.done('Doble autenticación restablecida: deberá activarla de nuevo.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo restablecer la doble autenticación.'),
    });
  }

  createZone() {
    this.api.createZone(this.zoneName).subscribe({
      next: () => {
        this.zoneName = '';
        this.done('Zona creada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo crear la zona.'),
    });
  }
  inviteZonal() {
    const z = this.zonal;
    this.api.inviteUser({ ...z, role: 'zonal', expected_end_date: z.expected_end_date || null }).subscribe({
      next: () => {
        this.done('Invitación enviada al pastor zonal.');
        this.zonal = { ...z, full_name: '', email: '', phone: '' };
      },
      error: (e) => this.fail(e, 'No se pudo invitar. Revisa los datos.'),
    });
  }
  createChurch() {
    const zone = this.zones()[0];
    if (!zone) {
      this.fail({ status: 0 }, 'No tienes una zona asignada.');
      return;
    }
    this.api.createChurch(zone.id, this.church.name, this.church.place).subscribe({
      next: () => {
        this.church = { name: '', place: '' };
        this.done('Iglesia creada.');
        this.load();
      },
      error: (e) => this.fail(e, 'No se pudo crear la iglesia.'),
    });
  }
  invitePastor() {
    const p = this.pastor;
    this.api.inviteUser({ ...p, role: 'pastor', start_date: p.start_date || null }).subscribe({
      next: () => {
        this.done('Invitación enviada al pastor.');
        this.pastor = { ...p, full_name: '', email: '', phone: '' };
      },
      error: (e) => this.fail(e, 'No se pudo invitar. Revisa los datos.'),
    });
  }
}
