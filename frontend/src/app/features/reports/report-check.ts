import { ReportDocument } from '../../core/models';
import { Problems } from '../../shared/form-check';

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
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const pesos = (value: number) => '$ ' + value.toLocaleString('es-CO');

const NUMBERS = 'escribe el valor sin puntos, comas ni signos.';

/** What stops the report from being saved, by field name, said the way the pastor sees it. */
export function reportProblems(doc: ReportDocument): Problems {
  fill(doc, [...COUNTS, 'previous_balance', 'special_sunday_offering', 'various_offerings']);
  doc.services.forEach((s) => fill(s, ['adults', 'children', 'tithes', 'offerings']));
  doc.donors.forEach((d) => fill(d, ['amount']));
  doc.expenses.forEach((e) => fill(e, ['amount']));

  const found: Problems = {};
  const need = (ok: boolean, field: string, message: string) => {
    if (!ok) found[field] = message;
  };

  for (const field of COUNTS) need(whole(doc[field], MAX_COUNT), field, `Aquí ${NUMBERS}`);

  doc.services.forEach((s, i) => {
    const row = `Culto ${i + 1}`;
    need(!!s.date, `d${i}`, `${row}: falta la fecha.`);
    need(whole(s.adults, MAX_COUNT), `a${i}`, `${row}, adultos: ${NUMBERS}`);
    need(whole(s.children, MAX_COUNT), `c${i}`, `${row}, niños: ${NUMBERS}`);
    need(whole(s.tithes, MAX_MONEY), `t${i}`, `${row}, diezmos: ${NUMBERS}`);
    need(whole(s.offerings, MAX_MONEY), `o${i}`, `${row}, ofrendas: ${NUMBERS}`);
  });

  const ids = new Set<string>();
  doc.donors.forEach((d, i) => {
    const row = `Donante ${i + 1}`;
    need(d.full_name.trim().length >= 2, `dn${i}`, `${row}: falta el nombre.`);
    need(d.document_id.trim().length >= 3, `dc${i}`, `${row}: falta la cédula.`);
    need(!d.document_id || !ids.has(d.document_id), `dc${i}`, `${row}: esa cédula ya está en la lista.`);
    ids.add(d.document_id);
    need(whole(d.amount, MAX_MONEY), `dv${i}`, `${row}, valor: ${NUMBERS}`);
  });

  doc.expenses.forEach((e, i) => {
    const row = `Gasto ${i + 1}`;
    need(!!e.name.trim(), `en${i}`, `${row}: falta el concepto. Complétalo o pulsa «Quitar».`);
    need(whole(e.amount, MAX_MONEY), `ev${i}`, `${row}, valor: ${NUMBERS}`);
  });

  need(whole(doc.special_sunday_offering, MAX_MONEY), 'special', `Aquí ${NUMBERS}`);
  need(whole(doc.various_offerings, MAX_MONEY), 'various', `Aquí ${NUMBERS}`);
  need(Number.isInteger(doc.previous_balance), 'prev', `Aquí ${NUMBERS}`);
  return found;
}

/** What else must hold to send it: the sums have to match. */
export function sendProblems(doc: ReportDocument): Problems {
  const found = reportProblems(doc);
  if (Object.keys(found).length) return found;
  const tithes = sum(doc.services.map((s) => s.tithes));
  const donors = sum(doc.donors.map((d) => d.amount));
  const offerings = sum(doc.services.map((s) => s.offerings)) + doc.special_sunday_offering;
  if (donors !== tithes)
    found[doc.donors.length ? 'dv0' : 'various'] =
      `Los donantes suman ${pesos(donors)} y los diezmos ${pesos(tithes)}: deben ser iguales.`;
  if (doc.various_offerings !== offerings)
    found['various'] = `«Ofrendas varias» debe ser ${pesos(offerings)}, el total de ofrendas del mes.`;
  return found;
}
