import { isEmail, only, showProblems } from '../../shared/form-check';
import { Component, ElementRef, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-forgot-password',
  imports: [FormsModule, Icon, RouterLink],
  template: `
    <div class="login" style="--bg: url('/login-background.jpg')">
      <div class="center">
        <main class="glass">
          <img class="logo-row" src="logo-row.png" alt="Logo de la Iglesia Cuadrangular" width="540" height="120" />
          <h1>Recuperar contraseña</h1>
          <div class="divider"><span></span></div>
          <p class="tagline">Te enviamos un enlace a tu correo</p>
          <form (ngSubmit)="submit()">
            <div class="field">
              <span class="badge"><app-icon name="user" /></span>
              <label
                >Correo <b class="req" aria-hidden="true">*</b>
                <input required type="email" name="email" [(ngModel)]="email" autocomplete="username"
              /></label>
            </div>
            @if (error()) {
              <p class="error" role="alert">{{ error() }}</p>
            }
            @if (sent()) {
              <p class="ok" role="status">
                Si ese correo tiene una cuenta, pronto llegará el enlace. Revisa también el spam.
              </p>
            }
            <button type="submit" class="cta" [disabled]="busy()"><app-icon name="check" /> Enviar enlace</button>
          </form>
          <p><a routerLink="/login">Volver al inicio de sesión</a></p>
        </main>
        <div class="divider cross" aria-hidden="true"><span>✝</span></div>
      </div>
    </div>
  `,
})
export class ForgotPassword {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  private auth = inject(AuthService);
  email = '';
  busy = signal(false);
  sent = signal(false);
  error = signal('');

  submit() {
    const problems = only({ email: !isEmail(this.email) && 'Escribe un correo válido, como nombre@gmail.com.' });
    if (!showProblems(this.host.nativeElement, problems)) return;
    this.error.set('');
    this.busy.set(true);
    this.auth.forgot(this.email.trim()).subscribe({
      next: () => {
        this.busy.set(false);
        this.sent.set(true);
      },
      error: () => {
        this.busy.set(false);
        this.error.set('No se pudo enviar. Revisa la conexión e inténtalo de nuevo.');
      },
    });
  }
}
