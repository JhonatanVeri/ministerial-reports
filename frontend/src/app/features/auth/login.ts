import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-login',
  imports: [FormsModule],
  template: `
    <main class="card narrow">
      <h1>Informes ministeriales</h1>
      <form (ngSubmit)="submit()">
        <label>Correo <input type="email" name="email" [(ngModel)]="email" required autocomplete="username" /></label>
        <label
          >Contraseña
          <input type="password" name="password" [(ngModel)]="password" required autocomplete="current-password"
        /></label>
        @if (needsCode()) {
          <label
            >{{ emailCode() ? 'Código enviado a tu correo' : 'Código de verificación (o un código de recuperación)' }}
            <input name="code" autocomplete="one-time-code" maxlength="12" [(ngModel)]="code" />
          </label>
        }
        @if (error()) {
          <p class="error" role="alert">{{ error() }}</p>
        }
        <button type="submit" [disabled]="busy()">Ingresar</button>
      </form>
    </main>
  `,
})
export class Login {
  private auth = inject(AuthService);
  private api = inject(ApiService);
  private router = inject(Router);
  email = '';
  password = '';
  busy = signal(false);
  error = signal('');
  needsCode = signal(false);
  code = '';
  emailCode = signal(false);

  constructor() {
    this.api.authConfig().subscribe({ next: (c) => this.emailCode.set(c.email_login_code), error: () => undefined });
  }

  submit() {
    this.busy.set(true);
    this.error.set('');
    this.auth.login(this.email, this.password, this.code).subscribe({
      next: (out) => {
        this.auth.accept(out);
        this.router.navigateByUrl(out.user.role === 'admin' ? '/admin' : '/');
      },
      error: (e) => {
        this.busy.set(false);
        if (e.status === 401 && e.error?.detail === 'two_factor_required') {
          this.needsCode.set(true);
          this.error.set(
            this.emailCode()
              ? 'Te enviamos un código de 6 dígitos a tu correo. Ingrésalo para continuar.'
              : 'Ingresa el código de tu aplicación autenticadora.',
          );
        } else if (e.status === 429) {
          this.error.set('Demasiados intentos fallidos. Espera unos minutos e intenta de nuevo.');
        } else {
          this.error.set(
            e.status === 401
              ? 'Correo, contraseña o código incorrectos.'
              : 'No se pudo iniciar sesión. Intenta de nuevo.',
          );
        }
      },
    });
  }
}
