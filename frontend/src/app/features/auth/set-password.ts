import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Icon } from '../../shared/icon';

/** Used for both the invitation link (/activate) and the reset link (/reset-password). */
@Component({
  selector: 'app-set-password',
  imports: [FormsModule, Icon, RouterLink],
  template: `
    <div class="login" style="--bg: url('/login-background.jpg')">
      <div class="center">
        <main class="glass">
          <img class="logo-row" src="logo-row.png" alt="Logo de la Iglesia Cuadrangular" width="540" height="120" />
          <h1>{{ invitation ? 'Activa tu cuenta' : 'Nueva contraseña' }}</h1>
          <div class="divider"><span></span></div>
          <p class="tagline">Mínimo 10 caracteres, con letras y números</p>
          <form (ngSubmit)="submit()">
            <div class="field">
              <span class="badge"><app-icon name="lock" /></span>
              <label
                >Contraseña
                <span class="pw">
                  <input
                    [type]="show() ? 'text' : 'password'"
                    name="password"
                    [(ngModel)]="password"
                    required
                    autocomplete="new-password"
                    placeholder="Escriba su contraseña"
                  />
                  <button
                    type="button"
                    class="eye"
                    (click)="show.set(!show())"
                    [attr.aria-label]="show() ? 'Ocultar contraseña' : 'Mostrar contraseña'"
                  >
                    <app-icon [name]="show() ? 'eyeoff' : 'eye'" />
                  </button>
                </span>
              </label>
            </div>
            @if (error()) {
              <p class="error" role="alert">{{ error() }}</p>
            }
            @if (done()) {
              <p class="ok" role="status">Contraseña actualizada. Ya puedes ingresar.</p>
            }
            <button type="submit" class="cta"><app-icon name="check" /> Guardar</button>
          </form>
          <p><a routerLink="/login">Ir al inicio de sesión</a></p>
        </main>
        <div class="divider cross"><span>✝</span></div>
      </div>
    </div>
  `,
})
export class SetPassword {
  private auth = inject(AuthService);
  private router = inject(Router);
  private token = inject(ActivatedRoute).snapshot.queryParamMap.get('token') ?? '';
  invitation = inject(ActivatedRoute).snapshot.routeConfig?.path === 'activate';
  password = '';
  show = signal(false);
  error = signal('');
  done = signal(false);

  submit() {
    this.error.set('');
    const fail = (e: { error?: { detail?: unknown } }) =>
      this.error.set(
        e.error?.detail === 'Invalid or expired link'
          ? 'El enlace no es válido, ya se usó o venció. Pide uno nuevo.'
          : 'No se pudo guardar. Revisa que la contraseña cumpla los requisitos.',
      );
    if (this.invitation) {
      this.auth.acceptInvitation(this.token, this.password).subscribe({
        next: (out) => {
          this.auth.accept(out);
          this.router.navigateByUrl(out.user.role === 'admin' ? '/admin' : '/');
        },
        error: fail,
      });
    } else {
      this.auth.reset(this.token, this.password).subscribe({
        next: () => {
          this.done.set(true);
          setTimeout(() => this.router.navigateByUrl('/login'), 1500);
        },
        error: fail,
      });
    }
  }
}
