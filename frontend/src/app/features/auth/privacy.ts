import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Icon } from '../../shared/icon';

@Component({
  selector: 'app-privacy',
  imports: [Icon],
  template: `
    <main class="card notice">
      <h1>Tratamiento de datos personales</h1>
      <p class="lead">
        Este sistema reúne información de las iglesias de la Zona Sur del Distrito Nororiente de la Iglesia Cristiana
        Cuadrangular para elaborar y revisar los informes mensuales.
      </p>
      <ul>
        <li>
          <span class="badge"><app-icon name="file" /></span>
          <div>
            <strong>Qué datos</strong>nombre, cédula y, de forma opcional, dirección de las personas que realizan
            donaciones, además de los datos de los pastores (nombre, correo y teléfono).
          </div>
        </li>
        <li>
          <span class="badge"><app-icon name="check" /></span>
          <div>
            <strong>Para qué</strong>certificar ofrendas y diezmos, elaborar el informe y el consolidado de la zona.
          </div>
        </li>
        <li>
          <span class="badge"><app-icon name="eye" /></span>
          <div>
            <strong>Quién los ve</strong>el pastor de cada iglesia y el pastor zonal de la zona. El administrador del
            sistema no ve los informes ni los directorios.
          </div>
        </li>
        <li>
          <span class="badge"><app-icon name="shield" /></span>
          <div>
            <strong>Tus derechos</strong>conocer, actualizar, rectificar y solicitar la supresión de los datos (Ley 1581
            de 2012). Para ejercerlos, contacta al pastor zonal o al administrador del Distrito.
          </div>
        </li>
      </ul>
      <p class="note">
        <app-icon name="info" /> Quien registra datos de terceros declara contar con su autorización para hacerlo.
      </p>
      @if (error()) {
        <p class="error" role="alert">{{ error() }}</p>
      }
      <div class="actions">
        <button type="button" (click)="accept()"><app-icon name="check" /> Acepto y continúo</button>
        <button type="button" class="secondary" (click)="auth.logout()">No acepto</button>
      </div>
    </main>
  `,
})
export class Privacy {
  auth = inject(AuthService);
  private router = inject(Router);
  error = signal('');

  accept() {
    this.auth.acceptDataNotice().subscribe({
      next: (user) => this.router.navigateByUrl(user.role === 'admin' ? '/admin' : '/'),
      error: () => this.error.set('No se pudo registrar la aceptación. Intenta de nuevo.'),
    });
  }
}
