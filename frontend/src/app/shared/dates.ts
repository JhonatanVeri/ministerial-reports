// Dates come from the API as ISO text. They are read as text on purpose: `new Date('2026-11-01')`
// is midnight UTC, which is still October in Colombia.
const MONTHS = [
  'enero',
  'febrero',
  'marzo',
  'abril',
  'mayo',
  'junio',
  'julio',
  'agosto',
  'septiembre',
  'octubre',
  'noviembre',
  'diciembre',
];

/** "2026-11-01" or "2026-11" → "noviembre de 2026". */
export function monthName(iso: string): string {
  const name = MONTHS[Number(iso.slice(5, 7)) - 1];
  return name ? `${name} de ${iso.slice(0, 4)}` : iso;
}

/** "2027-01-05" → "5 de enero de 2027". */
export function dayName(iso: string): string {
  const day = Number(iso.slice(8, 10));
  return day ? `${day} de ${monthName(iso)}` : iso;
}

export const capitalize = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);
