import { ReportDocument } from '../../core/models';
import { showProblems } from '../../shared/form-check';
import { passwordProblem, passwordStrength } from '../../shared/password-rules';
import { reportProblems, sendProblems } from './report-check';

describe('form checks', () => {
  const empty = () => ({ services: [], donors: [], expenses: [] }) as unknown as ReportDocument;

  it('accepts an empty draft and turns emptied boxes into zero', () => {
    const doc = empty();
    doc.converts = null as unknown as number;
    expect(reportProblems(doc)).toEqual({});
    expect(doc.converts).toBe(0);
  });

  it('points at the incomplete field', () => {
    const doc = empty();
    doc.expenses = [{ id: '1', name: '', amount: 0, is_sent: false }] as ReportDocument['expenses'];
    expect(reportProblems(doc)['en0']).toContain('Gasto 1: falta el concepto');
  });

  it('says how much the sums are off before sending', () => {
    const doc = empty();
    doc.special_sunday_offering = 5000;
    expect(sendProblems(doc)['various']).toContain('5.000');
  });

  it('marks the field and clears it once it is edited', () => {
    const root = document.createElement('div');
    root.innerHTML = '<input name="x" />';
    const field = root.querySelector('input')!;
    expect(showProblems(root, { x: 'Falta.' })).toBe(false);
    expect(field.getAttribute('aria-invalid')).toBe('true');
    field.dispatchEvent(new Event('input'));
    expect(root.querySelector('.field-error')).toBeNull();
  });

  it('says what a password is missing and rates it', () => {
    expect(passwordProblem('abcdefghijk')).toContain('número o un símbolo');
    expect(passwordProblem('clavesegura7')).toBeNull();
    expect(passwordStrength('Clave-Segura-2026')).toBe(4);
  });
});
