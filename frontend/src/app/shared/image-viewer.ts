import { Component, ElementRef, input, output, signal, viewChild } from '@angular/core';
import { BlurUp } from './blur-up';
import { Modal } from './dialogs';

/**
 * Picture viewer with magnification: click (or double tap) toggles a close-up at the point you touch,
 * the mouse wheel and the +/- buttons zoom smoothly, and the zoomed picture scrolls to pan.
 */
@Component({
  selector: 'app-image-viewer',
  imports: [Modal, BlurUp],
  template: `
    <app-modal [heading]="name()" (closed)="closed.emit()">
      <div #stage class="viewer-stage" (wheel)="wheel($event)">
        <img
          appBlurUp
          [src]="src()"
          [alt]="name()"
          [style.width.%]="zoom() * 100"
          [class.zoomed]="zoom() > 1"
          tabindex="0"
          role="button"
          [attr.aria-label]="zoom() > 1 ? 'Alejar' : 'Acercar'"
          (click)="toggle($event)"
          (keydown.enter)="toggle($event)"
          draggable="false"
        />
      </div>
      <div class="modal-actions viewer-actions">
        <button type="button" class="secondary" aria-label="Alejar" [disabled]="zoom() <= 1" (click)="step(-0.5)">
          −
        </button>
        <span class="hint" aria-live="polite">{{ zoom() * 100 }} %</span>
        <button type="button" class="secondary" aria-label="Acercar" [disabled]="zoom() >= 4" (click)="step(0.5)">
          +
        </button>
      </div>
    </app-modal>
  `,
})
export class ImageViewer {
  src = input.required<string>();
  name = input.required<string>();
  closed = output<void>();
  zoom = signal(1);
  private stage = viewChild.required<ElementRef<HTMLElement>>('stage');

  /** Changes the zoom and keeps the given point (0..1 of the picture) under the pointer. */
  private zoomTo(next: number, focus: { x: number; y: number } = { x: 0.5, y: 0.5 }) {
    const box = this.stage().nativeElement;
    this.zoom.set(Math.min(4, Math.max(1, next)));
    // wait for the new width, then scroll so the focus stays in view
    requestAnimationFrame(() => {
      box.scrollLeft = focus.x * box.scrollWidth - box.clientWidth / 2;
      box.scrollTop = focus.y * box.scrollHeight - box.clientHeight / 2;
    });
  }
  step(delta: number) {
    this.zoomTo(this.zoom() + delta);
  }
  toggle(event: Event) {
    const rect = (event.target as HTMLElement).getBoundingClientRect();
    const mouse = event instanceof MouseEvent;
    const focus = mouse
      ? { x: (event.clientX - rect.left) / rect.width, y: (event.clientY - rect.top) / rect.height }
      : { x: 0.5, y: 0.5 }; // from the keyboard, zoom on the centre
    this.zoomTo(this.zoom() > 1 ? 1 : 2.5, focus);
  }
  wheel(event: WheelEvent) {
    if (!event.ctrlKey && this.zoom() === 1 && event.deltaY > 0) return; // let the page scroll
    event.preventDefault();
    const rect = (event.target as HTMLElement).getBoundingClientRect();
    const focus = { x: (event.clientX - rect.left) / rect.width, y: (event.clientY - rect.top) / rect.height };
    this.zoomTo(this.zoom() + (event.deltaY < 0 ? 0.25 : -0.25), focus);
  }
}
