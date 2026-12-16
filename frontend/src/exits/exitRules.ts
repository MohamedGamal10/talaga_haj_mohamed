/**
 * Which ⋮ actions to offer on an Exit (mirrors backend RULES["exit"]; the server still decides).
 * Clerk: edit own Exits; delete own Exits never priced (a clerk's Exit still «awaiting» has had no price: ADR 0002).
 * Accountant: edit only. Admin: both.
 */
export function exitActions(
  user: { id: number; role: string },
  exit: { created_by?: number | null; review_status: string },
): { edit: boolean; delete: boolean } {
  if (user.role === 'admin') return { edit: true, delete: true };
  if (user.role === 'accountant') return { edit: true, delete: false };
  const own = exit.created_by === user.id;
  return { edit: own, delete: own && exit.review_status === 'awaiting' };
}
