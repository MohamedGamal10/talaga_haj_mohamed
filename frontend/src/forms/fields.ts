import { z } from 'zod';
import { parseNumber } from '../format';

// Messages are the backend's (app/errors.py) so a field reads the same whether zod or the server refuses it.
export const MSG = {
  weight: 'الوزن يجب أن يكون أكبر من صفر',
  sacks: 'عدد الشكاير يجب أن يكون أكبر من صفر',
  chamber: 'رقم العنبر يجب أن يكون أكبر من صفر',
  price: 'السعر يجب أن يكون أكبر من صفر',
  date: 'التاريخ غير صالح',
} as const;

/** A number typed in an input (Arabic-Indic or Western digits) that must be greater than zero. The form holds text; the output is a number. */
export const positiveNumber = (message: string) =>
  z.string().transform(parseNumber).refine((n) => Number.isFinite(n) && n > 0, message);

export const positiveInt = (message: string) =>
  z.string().transform(parseNumber).refine((n) => Number.isInteger(n) && n > 0, message);

/** A choice from a Select: the form holds the id as text («» = nothing chosen). */
export const requiredId = (message: string) =>
  z.string().min(1, message).transform(Number);

/** «YYYY-MM-DD» that is a real calendar day. */
export const isoDate = (message: string = MSG.date) =>
  z.string().refine((s) => {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
    if (!m) return false;
    const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
    return d.toISOString().slice(0, 10) === s;
  }, message);

/** Optional free text: blank becomes null on the wire. */
export const optionalText = z.string().transform((s) => s.trim() || null);

export function todayIso(now = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `${String(now.getFullYear())}-${p(now.getMonth() + 1)}-${p(now.getDate())}`;
}
