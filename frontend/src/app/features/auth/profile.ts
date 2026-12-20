import { DatePipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader } from '../../shared/ui';

@Component({
  selector: 'app-profile',
  imports: [FormsModule, RouterLink, DatePipe, Icon, PageHeader],
  template: `
    @if (auth.user(); as u) {
      <app-page-header icon="user" heading="Mi perfil" [subtitle]="u.email" />

      <section class="card">
        <h2>Mis datos</h2>
        <div class="form">
          <label>Nombre completo <input name="full_name" autocomplete="name" [(ngModel)]="name" /></label>
          <label>Teléfono <input name="phone" autocomplete="tel" [(ngModel)]="phone" /></label>
        </div>
        <p class="hint">El correo es tu usuario y no se cambia desde aquí.</p>
        <button type="button" (click)="saveData()"><app-icon name="check" /> Guardar datos</button>
      </section>

      <section class="card">
        <h2>Cambiar contraseña</h2>
        <div class="form">
          <label
            >Contraseña actual
            <input name="current" autocomplete="current-password" [type]="type()" [(ngModel)]="current"
          /></label>
          <label
            >Contraseña nueva <input name="next" autocomplete="new-password" [type]="type()" [(ngModel)]="next"
          /></label>
          <label
            >Repite la nueva <input name="repeat" autocomplete="new-password" [type]="type()" [(ngModel)]="repeat"
          /></label>
        </div>
        <p class="hint">
          Mínimo 10 caracteres, con letras y números o símbolos. Al cambiarla vuelves a iniciar sesión.
        </p>
        <button type="button" class="secondary" (click)="visible.set(!visible())">
          <app-icon [name]="visible() ? 'eyeoff' : 'eye'" /> {{ visible() ? 'Ocultar' : 'Ver' }}
        </button>
        <button type="button" (click)="savePassword()"><app-icon name="lock" /> Cambiar contraseña</button>
      </section>

      <section class="card">
        <h2>Mi sesión</h2>
        @if (u.last_login_at) {
          <p>
            Último ingreso: <strong>{{ u.last_login_at | date: 'dd/MM/yyyy h:mm a' }}</strong>
            @if (u.last_login_device) {
              desde {{ u.last_login_device }}
            }
          </p>
        }
        <p class="hint">
          Tu cuenta solo permite una sesión abierta: al entrar en otro equipo se cierra la anterior. Si no reconoces un
          ingreso, cambia la contraseña.
        </p>
        <button type="button" class="secondary" (click)="auth.logout()">
          <app-icon name="logout" /> Cerrar sesión
        </button>
        @if (u.role !== 'pastor') {
          <a class="action" routerLink="/security"><app-icon name="shield" /> Verificación en dos pasos</a>
        }
      </section>
    }
  `,
})
export class Profile {
  auth = inject(AuthService);
  private dialogs = inject(Dialogs);
  name = this.auth.user()?.full_name ?? '';
  phone = this.auth.user()?.phone ?? '';
  current = '';
  next = '';
  repeat = '';
  visible = signal(false);
  type = () => (this.visible() ? 'text' : 'password');

  saveData() {
    if (this.name.trim().length < 3) {
      this.dialogs.error('Escribe tu nombre completo.');
      return;
    }
    this.auth.updateProfile(this.name, this.phone).subscribe({
      next: () => this.dialogs.success('Datos guardados.'),
      error: () => this.dialogs.error('No se pudieron guardar los datos.'),
    });
  }

  savePassword() {
    if (this.next !== this.repeat) {
      this.dialogs.error('La contraseña nueva no coincide en los dos campos.');
      return;
    }
    this.auth.changePassword(this.current, this.next).subscribe({
      next: () => {
        this.dialogs.success('Contraseña cambiada. Inicia sesión con la nueva.');
        this.auth.clear();
      },
      error: (e) =>
        this.dialogs.error(
          e.status === 400
            ? 'La contraseña actual no es correcta.'
            : 'No se pudo cambiar. La nueva necesita mínimo 10 caracteres, con letras y números o símbolos.',
        ),
    });
  }
}
