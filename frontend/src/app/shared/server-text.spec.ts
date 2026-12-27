import { spanish } from './server-text';

describe('spanish', () => {
  it('translates fixed and numbered messages and leaves the rest', () => {
    expect(spanish('Unknown expense category')).toBe('Ese rubro de gastos no existe.');
    expect(spanish('At most 5 files per item')).toBe('Máximo 5 comprobantes por renglón.');
    expect(spanish('Algo más')).toBe('Algo más');
  });
});
