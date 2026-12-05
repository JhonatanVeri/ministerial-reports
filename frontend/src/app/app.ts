import { Component, inject } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';
import { AuthService } from './core/auth.service';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink],
  template: `
    @if (auth.user(); as u) {
      <header>
        <strong>Informes ministeriales</strong>
        <nav>
          @if (u.role !== 'admin') {
            <a routerLink="/">Reportes</a>
          }
          @if (u.role !== 'pastor') {
            <a routerLink="/admin">Administración</a>
          }
          @if (u.role !== 'admin') {
            <a routerLink="/directory">Directorio</a> <a routerLink="/access">Accesos</a>
          }
          @if (u.role === 'zonal') {
            <a routerLink="/zone">Mi zona</a> <a routerLink="/zone/parameters">Parámetros</a>
          }
          @if (u.role !== 'pastor') {
            <a routerLink="/security">Seguridad</a>
          }
          <span>{{ u.full_name }}</span>
          <button class="secondary" (click)="auth.logout()">Salir</button>
        </nav>
      </header>
    }
    <router-outlet />
  `,
})
export class App {
  auth = inject(AuthService);
}
