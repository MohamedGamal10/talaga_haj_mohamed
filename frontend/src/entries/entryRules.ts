/**
 * Which ⋮ actions to offer on an Entry (mirrors backend RULES["entry"]; the server still decides).
 * Clerk: own Entries, edit and delete. Accountant: edit only. Admin: both.
 */
export function entryActions(user: { id: number; role: string }, entry: { created_by: number | null }): { edit: boolean; delete: boolean } {
  if (user.role === 'admin') return { edit: true, delete: true };
  if (user.role === 'accountant') return { edit: true, delete: false };
  const own = entry.created_by === user.id;
  return { edit: own, delete: own };
}
