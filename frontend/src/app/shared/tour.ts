import {
  Component,
  ElementRef,
  effect,
  inject,
  Injectable,
  computed,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { Router } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { REPORT_TOUR, TOURS, TourStep } from './help-content';

type Name = 'main' | 'report';

/** Guided tour: shown on the first visit (per device), repeatable from the help button. */
@Injectable({ providedIn: 'root' })
export class TourService {
  private auth = inject(AuthService);
  private router = inject(Router);
  private name = signal<Name>('main');
  private index = signal<number | null>(null);

  readonly steps = computed(() => (this.name() === 'report' ? REPORT_TOUR : TOURS[this.auth.user()?.role ?? 'pastor']));
  readonly position = computed(() => this.index() ?? 0);
  readonly step = computed<TourStep | null>(() => {
    const i = this.index();
    return i === null ? null : (this.steps()[i] ?? null);
  });
  /** Who should see it now: signed in, data notice accepted. */
  private readonly reader = computed(() => {
    const user = this.auth.user();
    return user?.data_notice_accepted_at ? user.id : null;
  });

  constructor() {
    effect(() => {
      const reader = this.reader();
      untracked(() => {
        this.index.set(null);
        if (reader && !localStorage.getItem(this.key(reader, 'main'))) this.open('main');
      });
    });
  }

  start(name: Name = 'main') {
    this.open(name);
  }
  /** Opens a tour the person has not seen, unless another one is running. */
  offer(name: Name) {
    const user = this.reader();
    if (user && this.index() === null && !localStorage.getItem(this.key(user, name))) this.open(name);
  }
  next() {
    if (this.position() + 1 < this.steps().length) this.go(this.position() + 1);
    else this.finish();
  }
  back() {
    this.go(Math.max(0, this.position() - 1));
  }
  /** Skipping and finishing both mean "do not show it again". */
  finish() {
    const user = this.auth.user();
    if (user) localStorage.setItem(this.key(user.id, this.name()), '1');
    this.index.set(null);
  }

  private key(userId: string, name: Name) {
    return name === 'main' ? `mr.tour.${userId}` : `mr.tour.${name}.${userId}`;
  }
  private open(name: Name) {
    this.name.set(name);
    this.index.set(0);
  }
  private go(i: number) {
    this.index.set(i);
    const path = this.steps()[i].path;
    if (path) void this.router.navigateByUrl(path);
  }
}

interface Box {
  top: number;
  left: number;
  width: number;
  height: number;
}

const GAP = 14;
const PHONE = 860;

/** Where to put the card so that it does not cover what is lit up. */
export function placeCard(
  hole: Box | null,
  card: { width: number; height: number },
  view: { width: number; height: number },
) {
  const clamp = (v: number, max: number) => Math.max(8, Math.min(v, max - 8));
  if (!hole) return { left: (view.width - card.width) / 2, top: (view.height - card.height) / 2 };
  const bottom = hole.top + hole.height;
  const right = hole.left + hole.width;
  if (view.width <= PHONE) {
    // a sheet on the half of the screen the target is not using
    const below = hole.top + hole.height / 2 < view.height / 2;
    return { left: 8, top: below ? view.height - card.height - 8 : 8 };
  }
  const left = clamp(hole.left, view.width - card.width);
  const top = clamp(hole.top, view.height - card.height);
  if (right + GAP + card.width <= view.width) return { left: right + GAP, top };
  if (bottom + GAP + card.height <= view.height) return { left, top: bottom + GAP };
  if (hole.top - GAP - card.height >= 0) return { left, top: hole.top - GAP - card.height };
  if (hole.left - GAP - card.width >= 0) return { left: hole.left - GAP - card.width, top };
  return { left: view.width - card.width - 8, top: view.height - card.height - 8 };
}

@Component({
  selector: 'app-tour',
  template: `
    @if (tour.step(); as s) {
      <div class="tour-shade" [class.dim]="!hole()"></div>
      @if (hole(); as h) {
        <div
          class="tour-hole"
          [style.top.px]="h.top"
          [style.left.px]="h.left"
          [style.width.px]="h.width"
          [style.height.px]="h.height"
        ></div>
      }
      <aside
        #card
        class="tour"
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        [style.left.px]="spot().left"
        [style.top.px]="spot().top"
      >
        <p class="hint">Paso {{ tour.position() + 1 }} de {{ tour.steps().length }}</p>
        <h2 id="tour-title">{{ s.title }}</h2>
        <p>{{ s.text }}</p>
        <div class="tour-actions">
          <button type="button" class="link" data-tour-skip (click)="tour.finish()">Saltar</button>
          @if (tour.position() > 0) {
            <button type="button" class="secondary" (click)="tour.back()">Atrás</button>
          }
          <button type="button" data-tour-next (click)="tour.next()">
            {{ tour.position() + 1 === tour.steps().length ? 'Terminar' : 'Siguiente' }}
          </button>
        </div>
      </aside>
    }
  `,
})
export class Tour {
  tour = inject(TourService);
  private card = viewChild<ElementRef<HTMLElement>>('card');
  hole = signal<Box | null>(null);
  spot = signal({ left: 8, top: 8 });

  constructor() {
    effect((onCleanup) => {
      const step = this.tour.step();
      if (!step) return;
      let scrolled = false;
      // pages load their data after navigating, so keep looking and follow the element
      const follow = () => {
        const element = this.find(step.target);
        if (element && !scrolled) {
          scrolled = true;
          this.reveal(element);
        }
        this.measure(element);
      };
      untracked(() => this.hole.set(null));
      const first = setTimeout(follow);
      const timer = setInterval(follow, 120);
      onCleanup(() => {
        clearTimeout(first);
        clearInterval(timer);
      });
    });
  }

  private find(selector?: string): HTMLElement | null {
    if (!selector) return null;
    const visible = (e: HTMLElement | null) => {
      const r = e?.getBoundingClientRect();
      return !!r && r.width > 0 && r.right > 0 && r.left < innerWidth;
    };
    const element = document.querySelector<HTMLElement>(selector);
    if (visible(element)) return element;
    // on a phone the menu is closed: point at the button that opens it
    return selector.startsWith('.side') ? document.querySelector<HTMLElement>('.menu-btn') : null;
  }

  private reveal(element: HTMLElement) {
    if (innerWidth > PHONE) element.scrollIntoView({ block: 'center' });
    else window.scrollBy(0, element.getBoundingClientRect().top - 90);
  }

  private measure(element: HTMLElement | null) {
    let hole: Box | null = null;
    if (element) {
      const r = element.getBoundingClientRect();
      const top = Math.max(4, r.top - 6);
      const left = Math.max(4, r.left - 6);
      hole = {
        top,
        left,
        width: Math.min(innerWidth - 4, r.right + 6) - left,
        height: Math.min(innerHeight - 4, r.bottom + 6) - top,
      };
    }
    if (JSON.stringify(hole) !== JSON.stringify(this.hole())) this.hole.set(hole);
    const card = this.card()?.nativeElement;
    if (!card) return;
    const spot = placeCard(
      hole,
      { width: card.offsetWidth, height: card.offsetHeight },
      { width: innerWidth, height: innerHeight },
    );
    if (spot.left !== this.spot().left || spot.top !== this.spot().top) this.spot.set(spot);
  }
}
