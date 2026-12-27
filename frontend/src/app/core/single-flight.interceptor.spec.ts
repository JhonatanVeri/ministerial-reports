import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { singleFlightInterceptor } from './single-flight.interceptor';

describe('singleFlightInterceptor', () => {
  beforeEach(() =>
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([singleFlightInterceptor])), provideHttpClientTesting()],
    }),
  );

  it('sends a repeated change once and answers both callers', () => {
    const http = TestBed.inject(HttpClient);
    const got: unknown[] = [];
    http.post('/rubros', { name: 'a' }).subscribe((r) => got.push(r));
    http.post('/rubros', { name: 'a' }).subscribe((r) => got.push(r));
    TestBed.inject(HttpTestingController).expectOne('/rubros').flush({ id: 1 });
    expect(got).toEqual([{ id: 1 }, { id: 1 }]);
  });

  it('sends it again once the first one finished', () => {
    const http = TestBed.inject(HttpClient);
    const server = TestBed.inject(HttpTestingController);
    http.post('/rubros', { name: 'a' }).subscribe();
    server.expectOne('/rubros').flush({});
    http.post('/rubros', { name: 'a' }).subscribe();
    server.expectOne('/rubros').flush({});
  });
});
