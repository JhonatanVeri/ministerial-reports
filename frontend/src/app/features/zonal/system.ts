import { Component, inject, signal } from '@angular/core';
import { ApiService } from '../../core/api.service';
import { SystemCheck } from '../../core/models';
import { Dialogs } from '../../shared/dialogs';
import { Icon } from '../../shared/icon';
import { PageHeader } from '../../shared/ui';
import { LoadState, Loading } from '../../shared/loading';

@Component({
  selector: 'app-system',
  imports: [Loading, Icon, PageHeader],
  template: `
    <app-page-header icon="pulse" heading="Estado del sistema" subtitle="Servicios de los que depende la aplicación">
      <button type="button" class="secondary" (click)="load()"><app-icon name="history" /> Revisar de nuevo</button>
    </app-page-header>
    @if (load$.ready()) {
      <section class="card">
        <ul class="items">
          @for (c of checks(); track c.name) {
            <li>
              <span class="grow"
                ><strong>{{ c.name }}</strong> · {{ c.detail }}</span
              >
              <span class="pill" [attr.data-s]="c.ok ? 'received' : 'returned'">
                <app-icon [name]="c.ok ? 'check' : 'alert'" /> {{ c.ok ? 'Bien' : 'Revisar' }}
              </span>
            </li>
          } @empty {
            <li>Revisando…</li>
          }
        </ul>
        <button data-tour="send-test" type="button" (click)="sendTest()" [disabled]="sending()">
          <app-icon name="send" /> Enviarme un correo de prueba
        </button>
      </section>
    } @else {
      <app-loading [state]="load$" />
    }
  `,
})
export class SystemStatus {
  load$ = new LoadState();
  private api = inject(ApiService);
  private dialogs = inject(Dialogs);
  checks = signal<SystemCheck[]>([]);
  sending = signal(false);

  constructor() {
    this.load();
  }

  load() {
    this.checks.set([]);
    this.api
      .systemStatus()
      .pipe(this.load$.track())
      .subscribe({
        next: (list) => this.checks.set(list),
        error: () => undefined,
      });
  }

  sendTest() {
    this.sending.set(true);
    this.api.testEmail().subscribe({
      next: () => {
        this.sending.set(false);
        this.dialogs.success('Correo enviado a tu dirección. Revisa también el correo no deseado.');
      },
      error: () => {
        this.sending.set(false);
        this.dialogs.error('El correo no se pudo enviar. Revisa la configuración de correo en Vercel.');
      },
    });
  }
}
