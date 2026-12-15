import { PAGES } from '../layout/pages';

/** First path segments of the app's routes, taken from the one PAGES list (spec #36, legacy bug 6). */
export const APP_ROUTES: readonly string[] = PAGES.map((p) => p.path.split('/')[1] ?? '');

/**
 * `next` is accepted only as an internal path: one leading `/` (never `//`), no backslash or control
 * characters, and the first segment is one of the app's routes. Anything else gives null (landing page).
 */
export function safeNext(value: string | null | undefined): string | null {
  if (!value?.startsWith('/') || value.startsWith('//') || value.includes('\\')) return null;
  // eslint-disable-next-line no-control-regex
  if (/[\u0000-\u001f\u007f]/.test(value)) return null;
  const first = value.slice(1).split(/[/?#]/, 1)[0] ?? '';
  return APP_ROUTES.includes(first) ? value : null;
}
