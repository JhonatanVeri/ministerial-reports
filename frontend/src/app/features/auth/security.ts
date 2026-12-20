import { Problems, only, showProblems, tooShort } from '../../shared/form-check';
import { Component, ElementRef, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { PageHeader } from '../../shared/ui';

@Component({
  selector: 'app-security',
  imports: [FormsModule, PageHeader],
  template: `
    <app-page-header icon="shield" heading="Seguridad de la cuenta" />
    <section data-tour="two-factor" class="card">
      <h2>Verificación en dos pasos</h2>
      @if (emailCode()) {
        <p class="hint">
          Cada vez que inicias sesión te enviamos un código de 6 dígitos a tu correo. No necesitas configurar nada más.
        </p>
      } @else {
        @if (message()) {
          <p [class]="isError() ? 'error' : 'ok'" role="status">{{ message() }}</p>
        }
        @if (recovery().length) {
          <div class="obs" role="alert">
            <p>
              <strong>Guarda estos códigos de recuperación.</strong> Cada uno sirve una sola vez si pierdes tu celular.
              No volverán a mostrarse.
            </p>
            <ul>
              @for (c of recovery(); track c) {
                <li>
                  <code>{{ c }}</code>
                </li>
              }
            </ul>
            <button type="button" class="secondary" (click)="recovery.set([])">Ya los guardé</button>
          </div>
        }
        @if (enabled()) {
          <p>
            Está <strong>activada</strong>. Para cambiar los códigos de recuperación o desactivarla escribe tu
            contraseña y un código actual (o uno de recuperación).
          </p>
          <label
            >Contraseña <b class="req" aria-hidden="true">*</b>
            <input required type="password" name="pw" [(ngModel)]="password" autocomplete="current-password"
          /></label>
          <label
            >Código <b class="req" aria-hidden="true">*</b> <input required name="c1" maxlength="12" [(ngModel)]="code"
          /></label>
          <button type="button" (click)="regenerate()">Generar nuevos códigos de recuperación</button>
          <button type="button" class="danger" (click)="disable()">Desactivar</button>
        } @else if (secret()) {
          <p>1. En tu aplicación autenticadora (Google Authenticator, Authy, etc.) agrega una cuenta con esta clave:</p>
          <p>
            <code>{{ secret() }}</code>
          </p>
          <p class="hint">O abre este enlace desde el celular: <a [href]="uri()">agregar cuenta</a></p>
          <p>2. Escribe el código de 6 dígitos que muestra la aplicación:</p>
          <label
            >Código <b class="req" aria-hidden="true">*</b>
            <input required name="c2" inputmode="numeric" maxlength="6" [(ngModel)]="code"
          /></label>
          <button type="button" (click)="enable()">Activar</button>
        } @else {
          <p>Añade un segundo paso al ingresar. Recomendado para el pastor zonal y el administrador.</p>
          <button type="button" (click)="start()">Configurar</button>
        }
      }
    </section>
  `,
})
export class Security {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  private auth = inject(AuthService);
  private api = inject(ApiService);
  emailCode = signal(false);
  secret = signal('');
  uri = signal('');
  enabled = signal(inject(AuthService).user()?.totp_enabled ?? false);
  message = signal('');
  isError = signal(false);
  recovery = signal<string[]>([]);
  code = '';
  password = '';

  constructor() {
    this.api.authConfig().subscribe({ next: (c) => this.emailCode.set(c.email_login_code), error: () => undefined });
  }

  private say(text: string, error = false) {
    this.message.set(text);
    this.isError.set(error);
  }

  start() {
    this.auth.twoFactorSetup().subscribe({
      next: (r) => {
        this.secret.set(r.secret);
        this.uri.set(r.uri);
        this.say('');
      },
      error: (e) => {
        if (e.status === 409) this.enabled.set(true);
        else this.say('No se pudo iniciar la configuración.', true);
      },
    });
  }
  private ready(problems: Problems): boolean {
    return showProblems(this.host.nativeElement, problems);
  }
  private withPassword(): boolean {
    return this.ready(
      only({ pw: !this.password && 'Escribe tu contraseña.', c1: tooShort(this.code, 6) && 'Escribe el código.' }),
    );
  }
  enable() {
    if (!this.ready(only({ c2: !/^\d{6}$/.test(this.code.trim()) && 'Son 6 números.' }))) return;
    this.auth.twoFactorEnable(this.code).subscribe({
      next: (r) => {
        this.enabled.set(true);
        this.secret.set('');
        this.code = '';
        this.recovery.set(r.recovery_codes);
        this.say('Verificación en dos pasos activada.');
      },
      error: () => this.say('El código no es válido. Revisa la hora de tu celular e intenta de nuevo.', true),
    });
  }
  regenerate() {
    if (!this.withPassword()) return;
    this.auth.newRecoveryCodes(this.password, this.code).subscribe({
      next: (r) => {
        this.recovery.set(r.recovery_codes);
        this.code = '';
        this.password = '';
        this.say('Códigos nuevos generados; los anteriores ya no sirven.');
      },
      error: () => this.say('Contraseña o código incorrectos.', true),
    });
  }
  disable() {
    if (!this.withPassword()) return;
    this.auth.twoFactorDisable(this.password, this.code).subscribe({
      next: () => {
        this.enabled.set(false);
        this.code = '';
        this.password = '';
        this.say('Verificación en dos pasos desactivada.');
      },
      error: () => this.say('Contraseña o código incorrectos.', true),
    });
  }
}
