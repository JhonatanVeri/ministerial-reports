import { capitalize, dayName, monthName } from './dates';

describe('dates in words', () => {
  it('names the month without shifting it by time zone', () => {
    expect(monthName('2026-11-01')).toBe('noviembre de 2026');
    expect(capitalize(monthName('2027-01'))).toBe('Enero de 2027');
  });

  it('names a day', () => {
    expect(dayName('2027-01-05')).toBe('5 de enero de 2027');
  });

  it('leaves unknown text as it is', () => {
    expect(monthName('')).toBe('');
  });
});
