import { Component, inject } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Icon } from './icon';

const SCREENS = {
  404: {
    title: 'Página no encontrada',
    text: 'La dirección que abriste no existe o cambió de lugar.',
  },
  403: {
    title: 'No tienes permiso',
    text: 'Tu cuenta no puede abrir esta sección. Si crees que es un error, habla con el administrador.',
  },
};

@Component({
  selector: 'app-error-screen',
  imports: [RouterLink, Icon],
  template: `
    <section class="card state">
      <p class="state-code">{{ code }}</p>
      <h1 class="plain">{{ screen.title }}</h1>
      <p>{{ screen.text }}</p>
      <a class="button" routerLink="/"><app-icon name="home" /> Volver al inicio</a>
    </section>
  `,
})
export class ErrorScreen {
  code: 403 | 404 = inject(ActivatedRoute).snapshot.data['code'] ?? 404;
  screen = SCREENS[this.code];
}
