import { Component, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-privacy',
  template: `
    <main class="card">
      <h1>Tratamiento de datos personales</h1>
      <p>
        Este sistema reúne información de las iglesias de la Zona Sur del Distrito Nororiente de la Iglesia Cristiana
        Cuadrangular para elaborar y revisar los informes mensuales.
      </p>
      <ul>
        <li>
          <strong>Qué datos:</strong> nombre, cédula y, de forma opcional, dirección de las personas que realizan
          donaciones, además de los datos de los pastores (nombre, correo y teléfono).
        </li>
        <li>
          <strong>Para qué:</strong> certificar ofrendas y diezmos, elaborar el reporte y el consolidado de la zona.
        </li>
        <li>
          <strong>Quién los ve:</strong> el pastor de cada iglesia y el pastor zonal de la zona. El administrador del
          sistema no ve los reportes ni los directorios.
        </li>
        <li>
          <strong>Tus derechos:</strong> conocer, actualizar, rectificar y solicitar la supresión de los datos (Ley 1581
          de 2012). Para ejercerlos, contacta al pastor zonal o al administrador del Distrito.
        </li>
        <li>Quien registra datos de terceros declara contar con su autorización para hacerlo.</li>
      </ul>
      @if (error()) {
        <p class="error" role="alert">{{ error() }}</p>
      }
      <button type="button" (click)="accept()">Acepto y continúo</button>
      <button type="button" class="secondary" (click)="auth.logout()">No acepto</button>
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
