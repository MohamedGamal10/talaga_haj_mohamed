// Display only: values are stored and sent as plain numbers and ISO dates (MASTER.md, Numbers).
const number = new Intl.NumberFormat('ar-EG', { maximumFractionDigits: 2 });
const twoDigits = new Intl.NumberFormat('ar-EG', { minimumIntegerDigits: 2, useGrouping: false });
const year = new Intl.NumberFormat('ar-EG', { useGrouping: false });

const money = new Intl.NumberFormat('ar-EG', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function formatNumber(value: number): string {
  return number.format(value).replaceAll('\u066C', ','); // Cairo has no Arabic thousands separator glyph: the fallback font drew it in another style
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

/** Money: always two decimals, Arabic-Indic digits. Takes the API's decimal string or a number. */
export function formatMoney(value: number | string): string {
  return money.format(Number(value)).replaceAll('\u066C', ',');
}
