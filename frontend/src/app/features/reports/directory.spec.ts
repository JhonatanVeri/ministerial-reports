import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { Directory } from './directory';

describe('Directory', () => {
  async function open(role: 'pastor' | 'zonal') {
    localStorage.setItem('mr.session', JSON.stringify({ token: 't', user: { id: 'u1', role } }));
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(Directory);
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges();
    http.expectOne('/api/churches').flush([{ id: 'c1', name: 'La Laguna' }]);
    http
      .expectOne('/api/churches/c1/directory')
      .flush([{ id: 'p1', full_name: 'Maria Lopez', document_id: '123', address: null, is_active: true }]);
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture.nativeElement as HTMLElement;
  }
  afterEach(() => localStorage.clear());

  it('lets the church pastor add, edit and switch people', async () => {
    const page = await open('pastor');
    expect(page.textContent).toContain('Agregar persona');
    expect(page.textContent).toContain('Editar');
    expect(page.querySelector('input.switch')).not.toBeNull();
  });

  it('is read-only for the zonal pastor', async () => {
    const page = await open('zonal');
    expect(page.textContent).toContain('Maria Lopez');
    expect(page.textContent).toContain('Descargar Excel');
    expect(page.textContent).not.toContain('Agregar persona');
    expect(page.textContent).not.toContain('Editar');
    expect(page.querySelector('input.switch')).toBeNull();
  });
});
