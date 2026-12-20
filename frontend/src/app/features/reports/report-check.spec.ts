import { ReportDocument } from '../../core/models';
import { reportProblem } from './report-check';

describe('reportProblem', () => {
  const empty = () => ({ services: [], donors: [], expenses: [] }) as unknown as ReportDocument;

  it('accepts an empty draft and turns emptied boxes into zero', () => {
    const doc = empty();
    doc.converts = null as unknown as number;
    expect(reportProblem(doc)).toBeNull();
    expect(doc.converts).toBe(0);
  });

  it('names the incomplete row', () => {
    const doc = empty();
    doc.expenses = [{ id: '1', name: '', amount: 0, is_sent: false }] as ReportDocument['expenses'];
    expect(reportProblem(doc)).toContain('Gasto 1: falta el concepto');
  });
});
