import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { SecurityPolicy } from '../../core/models';
import { Dialogs } from '../../shared/dialogs';
import { PageHeader } from '../../shared/ui';

@Component({
  selector: 'app-security',
  imports: [FormsModule, PageHeader],
  template: `
    <app-page-header icon="shield" heading="Seguridad del sistema" />
    <section data-tour="two-factor" class="card">
      <h2>Código de verificación por correo</h2>
      <p class="hint">
        Después de la contraseña, la persona recibe un código de 6 dígitos en su correo y lo escribe para entrar. No
        necesita instalar nada. Elige a quién se le pide.
      </p>
      @if (policy(); as p) {
        <ul class="items">
          @for (r of roles; track r.key) {
            <li>
              <span class="grow">
                {{ r.label }}
                <small class="hint">{{ r.hint }}</small>
              </span>
              <span class="switch-cell">
                <input
                  type="checkbox"
                  class="switch"
                  [attr.aria-label]="'Pedir código a ' + r.label"
                  [checked]="p[r.key]"
                  (change)="toggle(r.key, checked($event))"
                />
              </span>
            </li>
          }
        </ul>
      } @else {
        <p class="hint">Cargando…</p>
      }
      <p class="hint">
        Si el correo deja de funcionar y nadie puede entrar, apaga esto desde el servidor con
        <code>python -m app.cli two-factor-off</code>.
      </p>
    </section>
  `,
})
export class Security {
  private api = inject(ApiService);
  private dialogs = inject(Dialogs);
  policy = signal<SecurityPolicy | null>(null);
  roles: { key: keyof SecurityPolicy; label: string; hint: string }[] = [
    { key: 'admin', label: 'Administrador', hint: 'Recomendado: tiene acceso a toda la configuración.' },
    { key: 'zonal', label: 'Pastores zonales', hint: 'Recomendado: reciben y validan los informes.' },
    { key: 'pastor', label: 'Pastores de iglesia', hint: 'Opcional: añade un paso cada vez que ingresan.' },
  ];

  constructor() {
    this.api.securityPolicy().subscribe({
      next: (p) => this.policy.set(p),
      error: () => this.dialogs.error('No se pudo leer la configuración de seguridad.'),
    });
  }

  checked(event: Event) {
    return (event.target as HTMLInputElement).checked;
  }
  toggle(key: keyof SecurityPolicy, on: boolean) {
    const previous = this.policy();
    if (!previous) return;
    const next = { ...previous, [key]: on };
    this.policy.set(next);
    this.api.setSecurityPolicy(next).subscribe({
      next: (saved) => {
        this.policy.set(saved);
        this.dialogs.success(on ? 'Se pedirá el código por correo.' : 'Ya no se pedirá el código.');
      },
      error: () => {
        this.policy.set(previous);
        this.dialogs.error('No se pudo guardar el cambio.');
      },
    });
  }
}
