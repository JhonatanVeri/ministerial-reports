import { spanish } from './server-text';
import {
  AfterViewInit,
  Component,
  ElementRef,
  Injectable,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { Icon } from './icon';

export interface Question {
  title: string;
  message: string;
  confirmLabel: string;
  danger?: boolean;
}

/** App-wide notices: a passing confirmation, a blocking error and a yes/no question. */
@Injectable({ providedIn: 'root' })
export class Dialogs {
  readonly notice = signal('');
  readonly failure = signal('');
  readonly question = signal<(Question & { answer: (yes: boolean) => void }) | null>(null);
  private timer?: ReturnType<typeof setTimeout>;

  success(text: string) {
    this.notice.set(text);
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.notice.set(''), 4000);
  }
  error(text: string) {
    this.notice.set('');
    this.failure.set(spanish(text));
  }
  confirm(question: Question): Promise<boolean> {
    return new Promise((resolve) =>
      this.question.set({
        ...question,
        answer: (yes) => {
          this.question.set(null);
          resolve(yes);
        },
      }),
    );
  }
}

/** Centred window over the page. Render it inside an @if; Escape and the X emit `closed`. */
@Component({
  selector: 'app-modal',
  imports: [Icon],
  template: `
    <dialog #box class="modal" [attr.aria-label]="heading()" (cancel)="$event.preventDefault(); closed.emit()">
      <header>
        <h2>{{ heading() }}</h2>
        <button type="button" class="close" aria-label="Cerrar" (click)="closed.emit()">
          <app-icon name="close" />
        </button>
      </header>
      <ng-content />
    </dialog>
  `,
})
export class Modal implements AfterViewInit {
  heading = input.required<string>();
  closed = output<void>();
  private box = viewChild.required<ElementRef<HTMLDialogElement>>('box');

  ngAfterViewInit() {
    // jsdom (unit tests) has no showModal
    this.box().nativeElement.showModal?.();
  }
}

@Component({
  selector: 'app-dialog-host',
  imports: [Modal, Icon],
  template: `
    @if (dialogs.notice(); as text) {
      <p class="toast" role="status">
        <svg class="draw-check" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="12" cy="12" r="10" pathLength="1" />
          <path d="M7 12.5l3.2 3.2L17 9" pathLength="1" />
        </svg>
        {{ text }}
      </p>
    }
    @if (dialogs.failure(); as text) {
      <app-modal heading="No se pudo completar" (closed)="dialogs.failure.set('')">
        <p class="error" role="alert">{{ text }}</p>
        <div class="modal-actions">
          <button type="button" (click)="dialogs.failure.set('')">Aceptar</button>
        </div>
      </app-modal>
    }
    @if (dialogs.question(); as q) {
      <app-modal [heading]="q.title" (closed)="q.answer(false)">
        <p>{{ q.message }}</p>
        <div class="modal-actions">
          <button type="button" class="secondary" (click)="q.answer(false)">Cancelar</button>
          <button type="button" [class.danger]="q.danger" data-confirm (click)="q.answer(true)">
            {{ q.confirmLabel }}
          </button>
        </div>
      </app-modal>
    }
  `,
})
export class DialogHost {
  dialogs = inject(Dialogs);
}
