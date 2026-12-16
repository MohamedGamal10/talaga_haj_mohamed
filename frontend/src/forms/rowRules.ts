import type { Role } from '../auth/AuthProvider';

export interface RowActions { edit: boolean; delete: boolean }

/**
 * Which ⋮ actions a role gets on an Entry or an Exit (mirrors the backend RULES; the server still decides).
 * Admin: both. Accountant: edit only. Clerk: edit the rows they made, and delete them when `clerkMayDelete`.
 */
export function rowActions(role: Role, ownRow: boolean, clerkMayDelete = true): RowActions {
  if (role === 'admin') return { edit: true, delete: true };
  if (role === 'accountant') return { edit: true, delete: false };
  return { edit: ownRow, delete: ownRow && clerkMayDelete };
}
