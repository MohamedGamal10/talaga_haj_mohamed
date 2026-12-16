import { describe, expect, it } from 'vitest';
import { referenceOptions } from './referenceOptions';

describe('dropdown options of a reference list', () => {
  it('shows only the name when it is unique', () => {
    expect(referenceOptions([{ id: 1, name: 'أحمد', phone: '0100' }, { id: 2, name: 'علي', phone: null }]))
      .toEqual([{ value: '1', label: 'أحمد' }, { value: '2', label: 'علي' }]);
  });

  it('puts the phone, in Arabic-Indic digits, next to a name that appears more than once', () => {
    expect(referenceOptions([{ id: 1, name: 'أحمد', phone: '0100' }, { id: 2, name: ' أحمد ', phone: null }, { id: 3, name: 'أحمد', phone: '0111' }]))
      .toEqual([
        { value: '1', label: 'أحمد - ٠١٠٠' },
        { value: '2', label: ' أحمد ' },
        { value: '3', label: 'أحمد - ٠١١١' },
      ]);
  });

  it('treats names that differ only in case or spacing as the same name', () => {
    expect(referenceOptions([{ id: 1, name: 'A  b', phone: '1' }, { id: 2, name: 'a b', phone: '2' }]).map((o) => o.label))
      .toEqual(['A  b - ١', 'a b - ٢']);
  });
});
