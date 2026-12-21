import { AfterViewInit, Directive, ElementRef, inject, signal } from '@angular/core';

/** Shows a picture blurred until it has loaded, then sharpens it (`img[appBlurUp]`). */
@Directive({
  selector: 'img[appBlurUp]',
  host: { '[class.blur-up]': '!ready()', '(load)': 'ready.set(true)', '(error)': 'ready.set(true)' },
})
export class BlurUp implements AfterViewInit {
  private img = inject<ElementRef<HTMLImageElement>>(ElementRef).nativeElement;
  ready = signal(false);

  ngAfterViewInit() {
    if (this.img.complete) this.ready.set(true); // cached pictures are already there
  }
}
