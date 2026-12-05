import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, provideRouter } from '@angular/router';
import { Report } from '../../core/models';
import { ReportForm } from './report-form';

const report = (over: Partial<Report> = {}): Report =>
  ({
    id: 'r1',
    church_id: 'c1',
    church_name: 'Iglesia La Laguna',
    period: '2026-11-01',
    status: 'draft',
    version: 1,
    due_date: '2026-12-05',
    late_days: 0,
    submitted_at: null,
    received_at: null,
    pending_update: false,
    editable: true,
    document: {
      place: '',
      pastor_name: 'Pastor',
      converts: 0,
      reinstated: 0,
      integrated: 0,
      transferred: 0,
      retired: 0,
      baptized_water: 0,
      baptized_spirit: 0,
      divine_healing: 0,
      lay_members: 0,
      deaths: 0,
      active_members: 0,
      inactive_members: 0,
      adherents: 0,
      averages: {},
      previous_balance: 0,
      special_sunday_offering: 0,
      various_offerings: 0,
      services: [],
      donors: [],
      expenses: [],
    },
    summary: {
      tithes: 500000,
      offerings: 300000,
      total_entries: 800000,
      district: 80000,
      finca: 8000,
      total_expenses: 188000,
      cash_balance: 612000,
      total_to_send: 88000,
      donors_total: 0,
      tithes_match: true,
      offerings_match: true,
      members_total: 0,
      is_consistent: true,
      percent_lines: [],
      to_send: [],
    },
    ...over,
  }) as Report;

// the form restores local drafts asynchronously (IndexedDB), so let those promises finish
const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

describe('ReportForm', () => {
  let http: HttpTestingController;

  function open() {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: new Map([['id', 'r1']]) } } },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(ReportForm);
    fixture.detectChanges();
    http.expectOne('/api/reports/r1').flush(report());
    http.expectOne('/api/reports/r1/attachments').flush([]);
    http.expectOne('/api/reports/r1/observations').flush([]);
    return fixture;
  }

  it('shows the church, the month and the computed totals from the server', async () => {
    const fixture = open();
    await settle();
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';
    expect(text).toContain('Iglesia La Laguna');
    expect(text).toContain('2026-11');
    expect(text).toContain('800.000'); // total entradas
    expect(text).toContain('612.000'); // balance en caja
  });

  it('tells the user to reload when somebody else changed the report (409)', async () => {
    const fixture = open();
    await settle();
    fixture.detectChanges();
    fixture.componentInstance.save();
    http
      .expectOne({ method: 'PUT', url: '/api/reports/r1' })
      .flush({ detail: 'x' }, { status: 409, statusText: 'Conflict' });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Alguien más modificó este reporte');
  });

  it('keeps the edits on the device when the connection is lost (status 0)', async () => {
    const fixture = open();
    await settle();
    fixture.detectChanges();
    fixture.componentInstance.save();
    http.expectOne({ method: 'PUT', url: '/api/reports/r1' }).error(new ProgressEvent('error'), { status: 0 });
    fixture.detectChanges();
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('Sin conexión');
  });
});
