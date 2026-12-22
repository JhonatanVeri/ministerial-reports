import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Parameter } from '../../core/models';
import { Parameters } from './parameters';

describe('Parameters: the values in force before the zone sets its own', () => {
  function screen() {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    return TestBed.createComponent(Parameters).componentInstance;
  }

  it('lists 10 %, 1 % and day 5', () => {
    expect(
      screen()
        .initial()
        .map((d) => [d.key, d.value]),
    ).toEqual([
      ['district_pct', 1000],
      ['finca_pct', 100],
      ['deadline_day', 5],
    ]);
  });

  it('drops a value once the zone has its own, but keeps it for a single church override', () => {
    const page = screen();
    page.params.set([
      { key: 'district_pct', church_id: null, valid_to: null } as Parameter,
      { key: 'finca_pct', church_id: 'c1', valid_to: null } as Parameter,
    ]);
    expect(page.initial().map((d) => d.key)).toEqual(['finca_pct', 'deadline_day']);
  });

  it('pre-fills the form with the value to change, in the units the person types', () => {
    const page = screen();
    page.change('district_pct', 1000, 1000);
    expect(page.form).toMatchObject({ key: 'district_pct', value: 10, round_to: 1000, church_id: null });
    page.change('deadline_day', 5, 0);
    expect(page.form.value).toBe(5);
    expect(page.form.valid_from).toMatch(/^\d{4}-\d{2}$/);
  });
});
