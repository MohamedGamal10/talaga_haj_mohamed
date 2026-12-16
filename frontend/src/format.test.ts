import { describe, expect, it } from 'vitest';
import { formatDate, formatMoney, formatNumber, parseDigits } from './format';

describe('display formats', () => {
  it('shows numbers with Arabic-Indic digits, at most two decimals, no trailing zeros', () => {
    expect(formatNumber(12500)).toBe('١٢,٥٠٠');
    expect(formatNumber(18.5)).toBe('١٨٫٥');
    expect(formatNumber(0.125)).toBe('٠٫١٣');
  });

  it('shows money with two decimals', () => {
    expect(formatMoney('4.5')).toBe('٤٫٥٠');
    expect(formatMoney(56252.25)).toBe('٥٦,٢٥٢٫٢٥');
  });

  it('shows a date as day/month/year', () => {
    expect(formatDate('2026-03-07')).toBe('٠٧/٠٣/٢٠٢٦');
  });

  it('reads Arabic-Indic and Western digits typed by the user as plain digits', () => {
    expect(parseDigits('٢٠٢٦-٠٣-٠٧')).toBe('2026-03-07');
    expect(parseDigits('12')).toBe('12');
  });
});
