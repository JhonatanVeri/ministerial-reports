import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-security',
  imports: [FormsModule],
  template: `
    <h1>Seguridad de la cuenta</h1>
    <section class="card">
      <h2>Verificación en dos pasos</h2>
      @if (message()) { <p [class]="isError() ? 'error' : 'ok'" role="status">{{ message() }}</p> }
      @if (enabled()) {
        <p>Está <strong>activada</strong>. Para desactivarla escribe tu contraseña y un código actual.</p>
        <label>Contraseña <input type="password" name="pw" [(ngModel)]="password" autocomplete="current-password" /></label>
        <label>Código <input name="c1" inputmode="numeric" maxlength="6" [(ngModel)]="code" /></label>
        <button type="button" class="secondary" (click)="disable()">Desactivar</button>
      } @else if (secret()) {
        <p>1. En tu aplicación autenticadora (Google Authenticator, Authy, etc.) agrega una cuenta con esta clave:</p>
        <p><code>{{ secret() }}</code></p>
        <p class="hint">O abre este enlace desde el celular: <a [href]="uri()">agregar cuenta</a></p>
        <p>2. Escribe el código de 6 dígitos que muestra la aplicación:</p>
        <label>Código <input name="c2" inputmode="numeric" maxlength="6" [(ngModel)]="code" /></label>
        <button type="button" (click)="enable()">Activar</button>
      } @else {
        <p>Añade un segundo paso al ingresar. Recomendado para el pastor zonal y el administrador.</p>
        <button type="button" (click)="start()">Configurar</button>
      }
    </section>
  `,
})
export class Security {
  private auth = inject(AuthService);
  secret = signal('');
  uri = signal('');
  enabled = signal(inject(AuthService).user()?.totp_enabled ?? false);
  message = signal('');
  isError = signal(false);
  code = '';
  password = '';

  private say(text: string, error = false) { this.message.set(text); this.isError.set(error); }

  start() {
    this.auth.twoFactorSetup().subscribe({
      next: (r) => { this.secret.set(r.secret); this.uri.set(r.uri); this.say(''); },
      error: (e) => {
        if (e.status === 409) this.enabled.set(true);
        else this.say('No se pudo iniciar la configuración.', true);
      },
    });
  }
  enable() {
    this.auth.twoFactorEnable(this.code).subscribe({
      next: () => { this.enabled.set(true); this.secret.set(''); this.code = ''; this.say('Verificación en dos pasos activada.'); },
      error: () => this.say('El código no es válido. Revisa la hora de tu celular e intenta de nuevo.', true),
    });
  }
  disable() {
    this.auth.twoFactorDisable(this.password, this.code).subscribe({
      next: () => { this.enabled.set(false); this.code = ''; this.password = ''; this.say('Verificación en dos pasos desactivada.'); },
      error: () => this.say('Contraseña o código incorrectos.', true),
    });
  }
}
