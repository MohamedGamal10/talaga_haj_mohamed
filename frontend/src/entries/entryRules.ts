import type { Role } from '../auth/AuthProvider';
import { rowActions, type RowActions } from '../forms/rowRules';

/** Entry actions: a Clerk may edit and delete own Entries (mirrors backend RULES["entry"]). */
export function entryActions(user: { id: number; role: Role }, entry: { created_by: number | null }): RowActions {
  return rowActions(user.role, entry.created_by === user.id);
}
