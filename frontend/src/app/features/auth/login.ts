import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-login',
  imports: [FormsModule],
  template: `
    <main class="card narrow">
      <h1>Informes ministeriales</h1>
      <form (ngSubmit)="submit()">
        <label>Correo <input type="email" name="email" [(ngModel)]="email" required autocomplete="username" /></label>
        <label>Contraseña <input type="password" name="password" [(ngModel)]="password" required autocomplete="current-password" /></label>
        @if (error()) { <p class="error" role="alert">{{ error() }}</p> }
        <button type="submit" [disabled]="busy()">Ingresar</button>
      </form>
    </main>
  `,
})
export class Login {
  private auth = inject(AuthService);
  private router = inject(Router);
  email = '';
  password = '';
  busy = signal(false);
  error = signal('');

  submit() {
    this.busy.set(true);
    this.error.set('');
    this.auth.login(this.email, this.password).subscribe({
      next: (out) => { this.auth.accept(out); this.router.navigateByUrl(out.user.role === 'admin' ? '/admin' : '/'); },
      error: (e) => {
        this.busy.set(false);
        this.error.set(e.status === 401 ? 'Correo o contraseña incorrectos.' : 'No se pudo iniciar sesión. Intenta de nuevo.');
      },
    });
  }
}
