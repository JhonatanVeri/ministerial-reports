import { isEmail, only, showProblems } from '../../shared/form-check';
import { Component, DestroyRef, ElementRef, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink, Router } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { AuthService } from '../../core/auth.service';
import { LoginImage } from '../../core/models';
import { Icon } from '../../shared/icon';

const DEFAULT_GALLERY = [1, 2, 3, 4].map((n) => `/gallery/${n}.jpg`);

@Component({
  selector: 'app-login',
  imports: [FormsModule, Icon, RouterLink],
  template: `
    <div
      class="login"
      [class.custom-bg]="background()"
      [style.--bg]="'url(' + (background() || '/login-background.jpg') + ')'"
    >
      <div class="center">
        <main class="glass">
          <img class="logo-row" src="logo-row.png" alt="Logo de la Iglesia Cuadrangular" width="540" height="120" />
          <h1>ICC Distrito Nororiente</h1>
          <div class="divider"><span></span></div>
          <p class="tagline">
            «Jesucristo es el mismo ayer, hoy y por los siglos»
            <cite>Hebreos 13:8</cite>
          </p>
          <form (ngSubmit)="submit()">
            <div class="field">
              <span class="badge"><app-icon name="user" /></span>
              <label
                >Correo <b class="req" aria-hidden="true">*</b>
                <input
                  required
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
                >Contraseña <b class="req" aria-hidden="true">*</b>
                <span class="pw">
                  <input
                    required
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
            <p style="text-align: center"><a routerLink="/forgot-password">¿Olvidaste tu contraseña?</a></p>
          </form>
        </main>
        <div class="divider cross"><span>✝</span></div>
      </div>
      <aside class="strip" aria-hidden="true">
        <svg width="0" height="0" focusable="false">
          <defs>
            <clipPath id="frame1" clipPathUnits="objectBoundingBox">
              <path d="M0.1355 0.0000 L1.0000 0.0000 L1.0000 1.0000 L0.0438 1.0000 Q0.0000 1.0000 0.0063 0.9535 Z" />
            </clipPath>
            <clipPath id="frame2" clipPathUnits="objectBoundingBox">
              <path
                d="M0.1115 0.0490 Q0.1172 0.0000 0.1552 0.0000 L1.0000 0.0000 L1.0000 1.0000 L0.0379 1.0000 Q0.0000 1.0000 0.0057 0.9510 Z"
              />
            </clipPath>
            <clipPath id="frame3" clipPathUnits="objectBoundingBox">
              <path
                d="M0.0847 0.0566 Q0.0898 0.0000 0.1238 0.0000 L1.0000 0.0000 L0.9912 0.9427 Q0.9907 1.0000 0.9567 1.0000 L0.0341 1.0000 Q0.0000 1.0000 0.0051 0.9434 Z"
              />
            </clipPath>
            <clipPath id="frame4" clipPathUnits="objectBoundingBox">
              <path
                d="M0.0680 0.0622 Q0.0725 0.0000 0.1043 0.0000 L0.9681 0.0000 Q1.0000 0.0000 0.9957 0.0623 L0.9348 0.9377 Q0.9304 1.0000 0.8986 1.0000 L0.0319 1.0000 Q0.0000 1.0000 0.0045 0.9378 Z"
              />
            </clipPath>
          </defs>
        </svg>
        @for (url of visible(); track $index) {
          <figure><img [src]="url" alt="" [style.clip-path]="'url(#frame' + ($index + 1) + ')'" /></figure>
        }
      </aside>
    </div>
  `,
})
export class Login {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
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
  /**
   * Four frames. Uploaded pictures come first and the built-in ones fill the empty frames; with more
   * than four uploads they rotate softly every few seconds.
   */
  visible = computed(() => {
    const all = this.gallery().map((g) => g.url);
    if (all.length > 4) return Array.from({ length: 4 }, (_, i) => all[(this.offset() + i) % all.length]);
    return [...all, ...DEFAULT_GALLERY.slice(all.length)];
  });

  constructor() {
    const timer = setInterval(() => this.offset.update((o) => o + 1), 6000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
    this.api.loginImages().subscribe({ next: (i) => this.images.set(i), error: () => undefined });
    this.api.authConfig().subscribe({ next: (c) => this.emailCode.set(c.email_login_code), error: () => undefined });
  }

  submit() {
    const problems = only({
      email: !isEmail(this.email) && 'Escribe un correo válido, como nombre@gmail.com.',
      password: !this.password && 'Escribe tu contraseña.',
    });
    if (!showProblems(this.host.nativeElement, problems)) return;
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
