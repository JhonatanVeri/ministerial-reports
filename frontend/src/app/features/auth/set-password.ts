import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { AuthService } from '../../core/auth.service';

/** Used for both the invitation link (/activate) and the reset link (/reset). */
@Component({
  selector: 'app-set-password',
  imports: [FormsModule],
  template: `
    <main class="card narrow">
      <h1>{{ invitation ? 'Activa tu cuenta' : 'Nueva contraseña' }}</h1>
      <form (ngSubmit)="submit()">
        <label
          >Contraseña (mínimo 10 caracteres, con letras y números)
          <input type="password" name="pw" [(ngModel)]="password" required autocomplete="new-password" />
        </label>
        @if (error()) {
          <p class="error" role="alert">{{ error() }}</p>
        }
        @if (done()) {
          <p>Contraseña actualizada. Ya puedes ingresar.</p>
        }
        <button type="submit">Guardar</button>
      </form>
    </main>
  `,
})
export class SetPassword {
  private auth = inject(AuthService);
  private router = inject(Router);
  private token = inject(ActivatedRoute).snapshot.queryParamMap.get('token') ?? '';
  invitation = inject(ActivatedRoute).snapshot.routeConfig?.path === 'activate';
  password = '';
  error = signal('');
  done = signal(false);

  submit() {
    const fail = (e: { error?: { detail?: unknown } }) =>
      this.error.set(
        typeof e.error?.detail === 'string' ? e.error.detail : 'El enlace no es válido o la contraseña es muy débil.',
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
