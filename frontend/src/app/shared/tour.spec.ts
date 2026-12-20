import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../core/auth.service';
import { TourService } from './tour';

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
    localStorage.removeItem('mr.tour.u1');
    const tour = create();
    expect(tour.step()?.title).toBe('Bienvenido');
    tour.finish();
    expect(create().step()).toBeNull();
  });
});
