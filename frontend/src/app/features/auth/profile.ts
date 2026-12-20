import { PasswordRules, passwordProblem } from '../../shared/password-rules';
import { isPhone, only, showProblems, tooShort } from '../../shared/form-check';
import { DatePipe } from '@angular/common';
import { Component, ElementRef, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader } from '../../shared/ui';

@Component({
  selector: 'app-profile',
  imports: [FormsModule, RouterLink, DatePipe, Icon, PageHeader, PasswordRules],
  template: `
    @if (auth.user(); as u) {
      <app-page-header icon="user" heading="Mi perfil" [subtitle]="u.email" />

      <section class="card">
        <h2>Mis datos</h2>
        <div class="form">
          <label
            >Nombre completo <b class="req" aria-hidden="true">*</b>
            <input required name="full_name" autocomplete="name" [(ngModel)]="name"
          /></label>
          <label>Teléfono <input name="phone" autocomplete="tel" [(ngModel)]="phone" /></label>
        </div>
        <p class="hint">El correo es tu usuario y no se cambia desde aquí.</p>
        <button type="button" (click)="saveData()"><app-icon name="check" /> Guardar datos</button>
      </section>

      <section class="card">
        <h2>Cambiar contraseña</h2>
        <div class="form">
          <label
            >Contraseña actual <b class="req" aria-hidden="true">*</b>
            <input required name="current" autocomplete="current-password" [type]="type()" [(ngModel)]="current"
          /></label>
          <label
            >Contraseña nueva <b class="req" aria-hidden="true">*</b>
            <input required name="next" autocomplete="new-password" [type]="type()" [(ngModel)]="next"
          /></label>
          <label
            >Repite la nueva <b class="req" aria-hidden="true">*</b>
            <input required name="repeat" autocomplete="new-password" [type]="type()" [(ngModel)]="repeat"
          /></label>
        </div>
        <app-password-rules [password]="next" />
        <p class="hint">Al cambiarla vuelves a iniciar sesión.</p>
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
  private host: ElementRef<HTMLElement> = inject(ElementRef);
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
    const problems = only({
      full_name: tooShort(this.name, 3) && 'Escribe tu nombre completo.',
      phone: !!this.phone.trim() && !isPhone(this.phone) && 'El teléfono solo lleva números (mínimo 7).',
    });
    if (!showProblems(this.host.nativeElement, problems)) return;
    this.auth.updateProfile(this.name, this.phone).subscribe({
      next: () => this.dialogs.success('Datos guardados.'),
      error: () => this.dialogs.error('No se pudieron guardar los datos.'),
    });
  }

  savePassword() {
    const problems = only({
      current: !this.current && 'Escribe tu contraseña actual.',
      next: passwordProblem(this.next),
      repeat: this.next !== this.repeat && 'Las dos contraseñas no coinciden.',
    });
    if (!showProblems(this.host.nativeElement, problems)) return;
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
