import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { Church, ReportListItem } from '../../core/models';
import { ReportList } from './report-list';

const church = { id: 'c1', name: 'La Laguna' } as Church;
const item = (over: Partial<ReportListItem>): ReportListItem =>
  ({
    id: 'r1',
    church_id: 'c1',
    church_name: 'La Laguna',
    period: '2026-11-01',
    status: 'draft',
    due_date: '2026-12-05',
    late_days: 0,
    ...over,
  }) as ReportListItem;

describe('ReportList: what is missing to deliver', () => {
  function open(role: 'pastor' | 'zonal', reports: ReportListItem[]) {
    localStorage.setItem('mr.session', JSON.stringify({ token: 't', user: { id: 'u1', role } }));
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    expect(TestBed.inject(AuthService).user()?.role).toBe(role);
    const fixture = TestBed.createComponent(ReportList);
    fixture.componentInstance.month = '2026-11';
    fixture.componentInstance.reports.set(reports);
    return { list: fixture.componentInstance, http: TestBed.inject(HttpTestingController) };
  }
  afterEach(() => localStorage.clear());

  it('says the report still has to be created', () => {
    const { list } = open('pastor', []);
    expect(list.todo(church)?.title).toContain('Falta crear el informe de noviembre de 2026');
    expect(list.todo(church)?.ok).toBe(false);
  });

  it('turns green once it was sent or received', () => {
    const { list } = open('pastor', [item({ status: 'submitted' })]);
    expect(list.todo(church)?.title).toContain('espera la revisión');
    list.reports.set([item({ status: 'received' })]);
    expect(list.todo(church)).toMatchObject({ ok: true, link: 'r1' });
  });

  it('asks to fix the observations of a returned report', () => {
    const { list } = open('pastor', [item({ status: 'returned' })]);
    expect(list.todo(church)?.items.join(' ')).toContain('observaciones');
  });

  it('knows when the month already has a report, so no second one is offered', () => {
    const { list } = open('pastor', [item({ status: 'submitted' })]);
    expect(list.existing(church)?.id).toBe('r1');
    list.month = '2026-10';
    expect(list.existing(church)).toBeUndefined();
  });

  it('offers to copy only when the month right before has a report', () => {
    const { list } = open('pastor', []);
    expect(list.hasPrevious(church)).toBe(false); // first month: nothing to copy
    list.reports.set([item({ period: '2026-10-01' })]);
    expect(list.hasPrevious(church)).toBe(true);
    list.month = '2027-01';
    list.reports.set([item({ period: '2026-12-01' })]);
    expect(list.hasPrevious(church)).toBe(true);
  });

  it('says nothing to the zonal pastor', () => {
    const { list } = open('zonal', [item({})]);
    expect(list.todo(church)).toBeNull();
  });
});
