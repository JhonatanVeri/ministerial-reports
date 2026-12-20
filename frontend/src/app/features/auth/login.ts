import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { LoginImage } from '../../core/models';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-login',
  imports: [FormsModule, Icon],
  template: `
    <div
      class="login"
      [class.custom-bg]="background()"
      [style.--bg]="'url(' + (background() || '/login-background.jpg') + ')'"
    >
      <main class="glass">
        <img class="login-logo" src="logo.png" alt="Logo de la Iglesia Cuadrangular" width="120" height="120" />
        <h1>Informes Ministeriales</h1>
        <div class="divider"><span></span></div>
        <p class="tagline">Reportes mensuales de las iglesias de la zona</p>
        <form (ngSubmit)="submit()">
          <div class="field">
            <span class="badge"><app-icon name="user" /></span>
            <label
              >Correo
              <input
                type="email"
                name="email"
                [(ngModel)]="email"
                required
                autocomplete="username"
                placeholder="Ingrese su correo electrónico"
            /></label>
          </div>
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
                  autocomplete="current-password"
                  placeholder="Ingrese su contraseña"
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
          @if (needsCode()) {
            <div class="field">
              <span class="badge"><app-icon name="shield" /></span>
              <label
                >{{ emailCode() ? 'Código enviado a tu correo' : 'Código de verificación (o de recuperación)' }}
                <input name="code" autocomplete="one-time-code" maxlength="12" [(ngModel)]="code" />
              </label>
            </div>
          }
          @if (error()) {
            <p class="error" role="alert">{{ error() }}</p>
          }
          <button type="submit" class="cta" [disabled]="busy()"><app-icon name="login" /> Ingresar</button>
        </form>
        <div class="divider cross"><span>✝</span></div>
      </main>
      @if (gallery().length) {
        <aside class="strip" aria-hidden="true">
          @for (g of visible(); track g.id) {
            <img [src]="g.url" alt="" loading="lazy" />
          }
        </aside>
      }
    </div>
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
  show = signal(false);
  images = signal<LoginImage[]>([]);
  background = computed(() => this.images().find((i) => i.slot === 'background')?.url ?? '');
  gallery = computed(() => this.images().filter((i) => i.slot === 'gallery'));
  private offset = signal(0);
  /** Four pictures at a time; with more than four they rotate softly every few seconds. */
  visible = computed(() => {
    const all = this.gallery();
    if (all.length <= 4) return all;
    return Array.from({ length: 4 }, (_, i) => all[(this.offset() + i) % all.length]);
  });

  constructor() {
    const timer = setInterval(() => this.offset.update((o) => o + 1), 6000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
    this.api.loginImages().subscribe({ next: (i) => this.images.set(i), error: () => undefined });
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
