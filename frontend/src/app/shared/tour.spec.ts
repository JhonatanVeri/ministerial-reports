import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { placeCard, TourService } from './tour';

describe('TourService', () => {
  const user = { id: 'u1', role: 'pastor', data_notice_accepted_at: '2026-01-01' };

  function create(): TourService {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: AuthService, useValue: { user: signal(user) } }],
    });
    const tour = TestBed.inject(TourService);
    TestBed.tick();
    return tour;
  }

  it('opens on the first sign in and stays closed once skipped', () => {
    localStorage.clear();
    const tour = create();
    expect(tour.step()?.title).toBe('Bienvenido');
    tour.finish();
    expect(create().step()).toBeNull();
  });

  it('offers the report tour once, separately', () => {
    localStorage.setItem('mr.tour.u1', '1');
    localStorage.removeItem('mr.tour.report.u1');
    const tour = create();
    tour.offer('report');
    expect(tour.steps()[1].title).toBe('Cultos');
    tour.finish();
    tour.offer('report');
    expect(tour.step()).toBeNull();
  });

  it('keeps the card off the highlighted element', () => {
    const card = { width: 360, height: 200 };
    const view = { width: 1280, height: 800 };
    const hole = { top: 100, left: 20, width: 220, height: 50 };
    expect(placeCard(hole, card, view).left).toBeGreaterThanOrEqual(hole.left + hole.width);
  });
});
