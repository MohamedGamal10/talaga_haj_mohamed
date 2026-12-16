// Display only: values are stored and sent as plain numbers and ISO dates (MASTER.md, Numbers).
const number = new Intl.NumberFormat('ar-EG', { maximumFractionDigits: 2 });
const twoDigits = new Intl.NumberFormat('ar-EG', { minimumIntegerDigits: 2, useGrouping: false });
const year = new Intl.NumberFormat('ar-EG', { useGrouping: false });

const money = new Intl.NumberFormat('ar-EG', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** Cairo has no Arabic thousands separator glyph (the fallback font drew it in another style): use «,» instead. */
const withLatinSeparator = (formatted: string) => formatted.replaceAll('\u066C', ',');

export function formatNumber(value: number): string {
  return withLatinSeparator(number.format(value));
}

/** «YYYY-MM-DD» (as the API sends it) to «DD/MM/YYYY» in Arabic-Indic digits. */
export function formatDate(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number);
  if (y === undefined || m === undefined || d === undefined) return iso;
  return `${twoDigits.format(d)}/${twoDigits.format(m)}/${year.format(y)}`;
}

/** Turns Arabic-Indic (and Persian) digits typed by the user into Western digits. */
export function parseDigits(text: string): string {
  return text
    .replace(/[٠-٩]/g, (c) => String(c.charCodeAt(0) - 0x0660))
    .replace(/[۰-۹]/g, (c) => String(c.charCodeAt(0) - 0x06f0));
}

/** Money that may be missing (an Exit not priced yet): «—» for nothing. */
export function formatOptionalMoney(value: number | string | null | undefined): string {
  return value == null ? '—' : formatMoney(value);
}

/** Money: always two decimals, Arabic-Indic digits. Takes the API's decimal string or a number. */
export function formatMoney(value: number | string): string {
  return withLatinSeparator(money.format(Number(value)));
}

/** Western digits to Arabic-Indic, for a plain number shown inside an input (display only). */
export function toArabicDigits(text: string): string {
  return text.replace(/[0-9]/g, (c) => String.fromCharCode(0x0660 + Number(c)));
}

/** A number typed as text («١٢٫٥», «12.5», «1,250») to a number; NaN when it is not one. */
export function parseNumber(text: string): number {
  const plain = parseDigits(text).replace(/[٫،]/g, '.').replace(/[٬,\s]/g, '');
  return plain === '' ? Number.NaN : Number(plain);
}

/** A plain number as it is shown inside an input: Arabic-Indic digits and «٫», no thousands separators. */
export function numberToInput(value: number): string {
  return toArabicDigits(String(value)).replace('.', '٫');
}
