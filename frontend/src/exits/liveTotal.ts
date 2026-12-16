import { formatMoney, parseNumber } from '../format';

/** weight × price per kg, rounded half-up to 2 places (display only: the server computes the real total). */
export function liveTotal(weight: string, price: string): string | null {
  const w = parseNumber(weight);
  const p = parseNumber(price);
  if (!(w > 0) || !(p > 0)) return null;
  return formatMoney(Math.round(w * p * 100 + 1e-9) / 100);
}
