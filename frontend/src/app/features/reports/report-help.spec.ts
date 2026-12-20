import { ReportDocument } from '../../core/models';
import { liveTotals, nextSunday } from './report-help';

describe('report helpers', () => {
  it('offers the next free Sunday of the month', () => {
    expect(nextSunday('2026-11-01', [])).toBe('2026-11-01');
    expect(nextSunday('2026-11-01', ['2026-11-01'])).toBe('2026-11-08');
  });

  it('says how much the donors are short of the tithes', () => {
    const doc = {
      services: [{ tithes: 100, offerings: 40 }],
      donors: [{ amount: 70 }],
      special_sunday_offering: 5,
      various_offerings: 0,
    } as unknown as ReportDocument;
    expect(liveTotals(doc)).toEqual({ tithes: 100, donors: 70, offerings: 45, missing: 30, various: 0 });
  });
});
