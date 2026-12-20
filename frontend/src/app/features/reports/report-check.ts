import { ReportDocument } from '../../core/models';

const MAX_MONEY = 2_000_000_000;
const MAX_COUNT = 1_000_000;

const COUNTS = [
  'converts',
  'reinstated',
  'integrated',
  'transferred',
  'retired',
  'baptized_water',
  'baptized_spirit',
  'divine_healing',
  'lay_members',
  'deaths',
  'active_members',
  'inactive_members',
  'adherents',
] as const;

/** A number box that was emptied means zero; the server does not accept "nothing". */
function fill<T>(row: T, fields: readonly (keyof T)[]): void {
  for (const field of fields) row[field] ??= 0 as T[keyof T];
}

const whole = (value: number, max: number) => Number.isInteger(value) && value >= 0 && value <= max;

const NUMBERS = 'escribe los valores sin puntos, comas ni signos.';

/** First thing that stops the report from being saved, said the way the pastor sees it. */
export function reportProblem(doc: ReportDocument): string | null {
  fill(doc, [...COUNTS, 'previous_balance', 'special_sunday_offering', 'various_offerings']);
  doc.services.forEach((s) => fill(s, ['adults', 'children', 'tithes', 'offerings']));
  doc.donors.forEach((d) => fill(d, ['amount']));
  doc.expenses.forEach((e) => fill(e, ['amount']));

  if (COUNTS.some((field) => !whole(doc[field], MAX_COUNT))) return `En «Datos generales», ${NUMBERS}`;

  for (const [i, s] of doc.services.entries()) {
    const row = `Culto ${i + 1}`;
    if (!s.date) return `${row}: falta la fecha.`;
    if (
      ![s.adults, s.children].every((v) => whole(v, MAX_COUNT)) ||
      ![s.tithes, s.offerings].every((v) => whole(v, MAX_MONEY))
    )
      return `${row}: ${NUMBERS}`;
  }

  const ids = new Set<string>();
  for (const [i, d] of doc.donors.entries()) {
    const row = `Donante ${i + 1}`;
    if (d.full_name.trim().length < 2) return `${row}: falta el nombre.`;
    if (d.document_id.trim().length < 3) return `${row}: falta la cédula.`;
    if (ids.has(d.document_id)) return `${row}: esa cédula ya está en la lista.`;
    ids.add(d.document_id);
    if (!whole(d.amount, MAX_MONEY)) return `${row}: ${NUMBERS}`;
  }

  for (const [i, e] of doc.expenses.entries()) {
    const row = `Gasto ${i + 1}`;
    if (!e.name.trim()) return `${row}: falta el concepto. Complétalo o pulsa «Quitar».`;
    if (!whole(e.amount, MAX_MONEY)) return `${row}: ${NUMBERS}`;
  }

  if (!whole(doc.special_sunday_offering, MAX_MONEY) || !whole(doc.various_offerings, MAX_MONEY))
    return `En las ofrendas, ${NUMBERS}`;
  if (!Number.isInteger(doc.previous_balance)) return `En «Balance del mes anterior», ${NUMBERS}`;
  return null;
}
