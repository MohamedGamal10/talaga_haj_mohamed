/** First path segments of the app's routes. Add a route here when a ticket adds a page (spec #36, legacy bug 6). */
export const APP_ROUTES = ['entries', 'exits', 'review-queue', 'change-password'] as const;

/**
 * `next` is accepted only as an internal path: one leading `/` (never `//`), no backslash or control
 * characters, and the first segment is one of the app's routes. Anything else gives null (landing page).
 */
export function safeNext(value: string | null | undefined): string | null {
  if (!value?.startsWith('/') || value.startsWith('//') || value.includes('\\')) return null;
  // eslint-disable-next-line no-control-regex
  if (/[\u0000-\u001f\u007f]/.test(value)) return null;
  const first = value.slice(1).split(/[/?#]/, 1)[0] ?? '';
  return (APP_ROUTES as readonly string[]).includes(first) ? value : null;
}
