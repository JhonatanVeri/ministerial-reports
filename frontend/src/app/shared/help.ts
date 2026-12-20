import { Component, input, signal } from '@angular/core';
import { Icon } from './icon';

/** A small "i" that shows a short explanation on tap, so it also works on phones. */
@Component({
  selector: 'app-help',
  imports: [Icon],
  template: `
    <button
      type="button"
      class="help"
      [attr.aria-expanded]="open()"
      aria-label="Ayuda"
      (click)="$event.preventDefault(); $event.stopPropagation(); open.set(!open())"
      (blur)="open.set(false)"
    >
      <app-icon name="info" />
    </button>
    @if (open()) {
      <span class="help-text" role="note">{{ text() }}</span>
    }
  `,
})
export class Help {
  text = input.required<string>();
  open = signal(false);
}
