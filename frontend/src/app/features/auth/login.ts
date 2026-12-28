import { isEmail, only, showProblems } from '../../shared/form-check';
import { Component, ElementRef, effect, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink, Router } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Icon } from '../../shared/icon';
import { SignInFrame } from './sign-in-frame';

@Component({
  selector: 'app-login',
  imports: [FormsModule, Icon, RouterLink, SignInFrame],
  template: `
    <app-sign-in-frame>
      <main class="glass">
        @if (!needsCode()) {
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
            @if (error()) {
              <p class="error" role="alert">{{ error() }}</p>
            }
            <button type="submit" class="cta" [disabled]="busy() || done()"><app-icon name="login" /> Ingresar</button>
            <p style="text-align: center"><a routerLink="/forgot-password">¿Olvidaste tu contraseña?</a></p>
          </form>
        } @else {
          <section class="code-card">
            <span class="code-badge"><app-icon name="shield" /></span>
            <h2>Revisa tu correo</h2>
            <p class="hint">
              Enviamos un código de 6 dígitos a <strong>{{ maskedEmail() }}</strong>. Escríbelo para entrar.
            </p>
            <form (ngSubmit)="submit()">
              <input
                #codeBox
                name="code"
                class="code-input"
                inputmode="numeric"
                autocomplete="one-time-code"
                maxlength="6"
                placeholder="······"
                aria-label="Código de 6 dígitos"
                [ngModel]="code"
                (ngModelChange)="onCode($event)"
              />
              @if (error()) {
                <p class="error" role="alert">{{ error() }}</p>
              }
              <button type="submit" class="cta" [disabled]="busy() || done() || code.length < 6">
                <app-icon name="check" /> Verificar código
              </button>
            </form>
            <p class="hint">
              ¿No llegó? Revisa spam o
              <button type="button" class="link" [disabled]="busy()" (click)="resend()">envía un código nuevo</button>
            </p>
            <p class="hint">
              <button type="button" class="link" (click)="back()">Usar otra cuenta</button>
            </p>
          </section>
        }
        @if (done()) {
          <div class="welcome" role="status" aria-live="polite">
            <svg viewBox="0 0 52 52" width="96" height="96" aria-hidden="true">
              <circle class="ring" cx="26" cy="26" r="23" fill="none" />
              <path class="tick" fill="none" d="M15 27l8 8 15-17" />
            </svg>
            <strong>¡Verificado!</strong>
            <span>Entrando…</span>
            <i class="spark s1"></i><i class="spark s2"></i><i class="spark s3"></i><i class="spark s4"></i>
            <i class="spark s5"></i><i class="spark s6"></i>
          </div>
        }
      </main>
    </app-sign-in-frame>
  `,
  styles: `
    main.glass {
      position: relative;
    }
    .code-card {
      display: grid;
      justify-items: center;
      gap: 0.7rem;
      padding: 0.6rem 0.4rem 0.4rem;
      animation: soft-in 0.3s ease-out both;
      h2 {
        margin: 0;
      }
      p {
        margin: 0;
        max-width: 30ch;
      }
      form {
        display: grid;
        gap: 0.8rem;
        width: min(320px, 100%);
      }
    }
    .code-badge {
      display: grid;
      place-items: center;
      width: 64px;
      height: 64px;
      border-radius: 50%;
      background: #ffffffd9;
      box-shadow: 0 6px 18px #1b2a4a24;
      color: var(--c);
      scale: 1.3;
      margin: 0.5rem 0 0.7rem;
    }
    .code-input {
      width: 100%;
      padding: 0.7rem 0.4rem;
      border-radius: 999px;
      border: 1px solid #ffffffe6;
      background: #ffffffd9;
      box-sizing: border-box;
      font-size: 1.6rem;
      letter-spacing: 0.55em;
      text-align: center;
      font-variant-numeric: tabular-nums;
    }
    .link {
      background: none;
      border: 0;
      padding: 0;
      color: inherit;
      text-decoration: underline;
      cursor: pointer;
      font: inherit;
    }
    .welcome {
      position: absolute;
      inset: 0;
      display: grid;
      place-content: center;
      justify-items: center;
      gap: 0.35rem;
      border-radius: inherit;
      background: rgba(255, 255, 255, 0.94);
      color: #1b5e3b;
      animation: fade 0.25s ease-out both;
      overflow: hidden;
    }
    .welcome svg {
      overflow: visible;
    }
    .ring {
      stroke: #2e9e63;
      stroke-width: 3;
      stroke-dasharray: 145;
      stroke-dashoffset: 145;
      transform-origin: center;
      animation:
        draw 0.55s ease-out 0.1s forwards,
        pop 0.45s ease-out 0.6s;
    }
    .tick {
      stroke: #2e9e63;
      stroke-width: 4;
      stroke-linecap: round;
      stroke-linejoin: round;
      stroke-dasharray: 40;
      stroke-dashoffset: 40;
      animation: draw 0.35s ease-out 0.55s forwards;
    }
    .welcome strong {
      font-size: 1.3rem;
      opacity: 0;
      animation: rise 0.35s ease-out 0.7s forwards;
    }
    .welcome span {
      opacity: 0;
      animation: rise 0.35s ease-out 0.85s forwards;
    }
    .spark {
      position: absolute;
      top: 38%;
      left: 50%;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: #e0b341;
      opacity: 0;
      animation: burst 0.8s ease-out 0.7s forwards;
    }
    .s1 {
      --x: -70px;
      --y: -50px;
    }
    .s2 {
      --x: 70px;
      --y: -55px;
      background: #2e9e63;
    }
    .s3 {
      --x: -90px;
      --y: 10px;
      background: #2e9e63;
    }
    .s4 {
      --x: 90px;
      --y: 5px;
    }
    .s5 {
      --x: -40px;
      --y: 70px;
    }
    .s6 {
      --x: 45px;
      --y: 72px;
      background: #2e9e63;
    }
    @keyframes draw {
      to {
        stroke-dashoffset: 0;
      }
    }
    @keyframes pop {
      50% {
        transform: scale(1.12);
      }
    }
    @keyframes fade {
      from {
        opacity: 0;
      }
    }
    @keyframes rise {
      from {
        opacity: 0;
        transform: translateY(8px);
      }
      to {
        opacity: 1;
        transform: none;
      }
    }
    @keyframes burst {
      0% {
        opacity: 1;
        transform: translate(0, 0) scale(1);
      }
      100% {
        opacity: 0;
        transform: translate(var(--x), var(--y)) scale(0.4);
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .welcome,
      .welcome * {
        animation-duration: 0.01s !important;
        animation-delay: 0s !important;
      }
    }
  `,
})
export class Login {
  private host: ElementRef<HTMLElement> = inject(ElementRef);
  private auth = inject(AuthService);
  private router = inject(Router);
  email = '';
  password = '';
  busy = signal(false);
  error = signal('');
  needsCode = signal(false);
  code = '';
  done = signal(false);
  show = signal(false);
  private codeBox = viewChild<ElementRef<HTMLInputElement>>('codeBox');
  /** a***@gmail.com: enough to recognise the address without exposing it to somebody looking over a shoulder. */
  maskedEmail() {
    const [name, domain] = this.email.trim().split('@');
    return name && domain ? `${name[0]}${'•'.repeat(Math.max(2, name.length - 1))}@${domain}` : this.email;
  }

  back() {
    this.needsCode.set(false);
    this.code = '';
    this.password = '';
    this.error.set('');
  }

  constructor() {
    effect(() => this.codeBox()?.nativeElement.focus()); // the cursor is already in the code box
  }

  /** Types only digits and sends by itself as soon as the sixth one is in. */
  onCode(value: string) {
    this.code = (value ?? '').replace(/\D/g, '').slice(0, 6);
    if (this.code.length === 6 && !this.busy()) this.submit();
  }

  resend() {
    this.code = '';
    this.busy.set(true);
    this.auth.login(this.email, this.password).subscribe({
      next: () => this.busy.set(false),
      error: (e) => {
        this.busy.set(false);
        this.error.set(
          e.status === 401 && e.error?.detail === 'two_factor_required'
            ? 'Te enviamos un código nuevo. Si lo pediste hace un momento, usa el último que llegó.'
            : 'No se pudo enviar el código. Intenta de nuevo.',
        );
      },
    });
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
        const go = () => {
          this.auth.accept(out);
          this.router.navigateByUrl(out.user.role === 'admin' ? '/admin' : '/');
        };
        if (!this.needsCode()) return go();
        this.done.set(true); // a short celebration before entering
        setTimeout(go, 1500);
      },
      error: (e) => {
        this.busy.set(false);
        if (e.status === 401 && e.error?.detail === 'two_factor_required') {
          this.needsCode.set(true);
          this.code = '';
          this.error.set('');
        } else if (e.status === 503 && e.error?.detail === 'code_not_sent') {
          this.error.set('No pudimos enviar el código por correo. Intenta de nuevo en un momento.');
        } else if (e.status === 429) {
          this.error.set('Demasiados intentos fallidos. Espera unos minutos e intenta de nuevo.');
        } else {
          this.error.set(
            e.status === 401
              ? this.needsCode()
                ? 'El código es incorrecto o venció. Revisa tu correo o pide uno nuevo.'
                : 'Correo o contraseña incorrectos.'
              : 'No se pudo iniciar sesión. Intenta de nuevo.',
          );
        }
      },
    });
  }
}
