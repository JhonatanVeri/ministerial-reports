import { ReportDocument } from '../../core/models';

/** What the screen shows while typing; the server still computes the official figures. */
export function liveTotals(doc: ReportDocument) {
  const sum = (values: (number | null)[]) => values.reduce<number>((a, b) => a + (b ?? 0), 0);
  const tithes = sum(doc.services.map((s) => s.tithes));
  const donors = sum(doc.donors.map((d) => d.amount));
  const offerings = sum(doc.services.map((s) => s.offerings)) + (doc.special_sunday_offering ?? 0);
  return { tithes, donors, offerings, missing: tithes - donors, various: doc.various_offerings ?? 0 };
}

/** The first Sunday of the month that has no service yet, or nothing when all are taken. */
export function nextSunday(period: string, taken: string[]): string {
  const [year, month] = period.split('-').map(Number);
  for (let day = 1; day <= 31; day++) {
    const date = new Date(Date.UTC(year, month - 1, day));
    if (date.getUTCMonth() !== month - 1) break;
    const iso = date.toISOString().slice(0, 10);
    if (date.getUTCDay() === 0 && !taken.includes(iso)) return iso;
  }
  return '';
}
