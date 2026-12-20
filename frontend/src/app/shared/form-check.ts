/** Field problems shown where they are: the field is marked, explained and brought into view. */
export type Problems = Record<string, string>;

export const isEmail = (value: string) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value.trim());
export const isPhone = (value: string) => /^\+?[\d\s-]{7,20}$/.test(value.trim());
export const tooShort = (value: string | null | undefined, min: number) => (value ?? '').trim().length < min;

/** Keeps only the rules that failed: `{ name: condition && 'message' }`. */
export function only(rules: Record<string, string | false | null | undefined>): Problems {
  return Object.fromEntries(Object.entries(rules).filter(([, message]) => message)) as Problems;
}

export function clearProblems(root: HTMLElement): void {
  root.querySelectorAll('.field-error').forEach((e) => e.remove());
  root.querySelectorAll('[aria-invalid]').forEach((e) => e.removeAttribute('aria-invalid'));
}

/** Fields are found by their `name` attribute. Returns true when there is nothing to fix. */
export function showProblems(root: HTMLElement, problems: Problems): boolean {
  clearProblems(root);
  let first: HTMLElement | null = null;
  for (const [name, message] of Object.entries(problems)) {
    const field = root.querySelector<HTMLElement>(`[name="${name}"]`);
    if (!field) continue;
    const note = document.createElement('small');
    note.className = 'field-error';
    note.setAttribute('role', 'alert');
    note.textContent = message;
    field.setAttribute('aria-invalid', 'true');
    // inside a row of inputs the explanation goes under the whole row
    (field.closest('.row, .pw') ?? field).after(note);
    const fixed = () => {
      note.remove();
      field.removeAttribute('aria-invalid');
    };
    field.addEventListener('input', fixed, { once: true });
    field.addEventListener('change', fixed, { once: true });
    first ??= field;
  }
  first?.scrollIntoView?.({ block: 'center' });
  first?.focus({ preventScroll: true });
  return Object.keys(problems).length === 0;
}
