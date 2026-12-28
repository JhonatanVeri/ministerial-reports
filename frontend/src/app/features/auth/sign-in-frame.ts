import { Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { ApiService } from '../../core/api.service';
import { LoginImage } from '../../core/models';
import { BlurUp } from '../../shared/blur-up';

const DEFAULT_GALLERY = [1, 2, 3, 4].map((n) => `/gallery/${n}.jpg`);

/** The look shared by the sign-in and password screens: background, card column and photos. */
@Component({
  selector: 'app-sign-in-frame',
  imports: [BlurUp],
  host: { style: 'display: contents' },
  template: `
    <div
      class="login"
      [class.custom-bg]="background()"
      [style.--bg]="'url(' + (background() || '/login-background.jpg') + ')'"
    >
      <div class="center">
        <ng-content />
        <div class="divider cross" aria-hidden="true"><span>✝</span></div>
      </div>
      <aside class="strip" aria-hidden="true">
        <svg width="0" height="0" focusable="false">
          <defs>
            <clipPath id="frame1" clipPathUnits="objectBoundingBox">
              <path d="M0.1355 0.0000 L1.0000 0.0000 L1.0000 1.0000 L0.0438 1.0000 Q0.0000 1.0000 0.0063 0.9535 Z" />
            </clipPath>
            <clipPath id="frame2" clipPathUnits="objectBoundingBox">
              <path
                d="M0.1115 0.0490 Q0.1172 0.0000 0.1552 0.0000 L1.0000 0.0000 L1.0000 1.0000 L0.0379 1.0000 Q0.0000 1.0000 0.0057 0.9510 Z"
              />
            </clipPath>
            <clipPath id="frame3" clipPathUnits="objectBoundingBox">
              <path
                d="M0.0847 0.0566 Q0.0898 0.0000 0.1238 0.0000 L1.0000 0.0000 L0.9912 0.9427 Q0.9907 1.0000 0.9567 1.0000 L0.0341 1.0000 Q0.0000 1.0000 0.0051 0.9434 Z"
              />
            </clipPath>
            <clipPath id="frame4" clipPathUnits="objectBoundingBox">
              <path
                d="M0.0680 0.0622 Q0.0725 0.0000 0.1043 0.0000 L0.9681 0.0000 Q1.0000 0.0000 0.9957 0.0623 L0.9348 0.9377 Q0.9304 1.0000 0.8986 1.0000 L0.0319 1.0000 Q0.0000 1.0000 0.0045 0.9378 Z"
              />
            </clipPath>
          </defs>
        </svg>
        @for (url of visible(); track $index) {
          <figure>
            @for (shown of [url]; track shown) {
              <img
                appBlurUp
                animate.enter="fade-in"
                animate.leave="fade-out"
                [src]="shown"
                alt=""
                [style.clip-path]="'url(#frame' + ($index + 1) + ')'"
              />
            }
          </figure>
        }
      </aside>
    </div>
  `,
})
export class SignInFrame {
  private api = inject(ApiService);
  private images = signal<LoginImage[]>([]);
  background = computed(() => this.images().find((i) => i.slot === 'background')?.url ?? '');
  private gallery = computed(() => this.images().filter((i) => i.slot === 'gallery'));
  private offset = signal(0);
  /**
   * Four frames. Uploaded pictures come first and the built-in ones fill the empty frames; with more
   * than four uploads they rotate softly every few seconds.
   */
  visible = computed(() => {
    const all = this.gallery().map((g) => g.url);
    if (all.length > 4) return Array.from({ length: 4 }, (_, i) => all[(this.offset() + i) % all.length]);
    return [...all, ...DEFAULT_GALLERY.slice(all.length)];
  });

  constructor() {
    const timer = setInterval(() => this.offset.update((o) => o + 1), 6000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
    this.api.loginImages().subscribe({ next: (i) => this.images.set(i), error: () => undefined });
  }
}
