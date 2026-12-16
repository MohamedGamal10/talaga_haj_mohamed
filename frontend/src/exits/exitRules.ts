import type { Role } from '../auth/AuthProvider';
import { rowActions, type RowActions } from '../forms/rowRules';

/**
 * Exit actions (mirrors backend RULES["exit"]): a Clerk edits own Exits, and deletes own Exits never priced
 * (a clerk's Exit still «awaiting» has had no price: ADR 0002).
 */
export function exitActions(
  user: { id: number; role: Role },
  exit: { created_by?: number | null; review_status: string },
): RowActions {
  return rowActions(user.role, exit.created_by === user.id, exit.review_status === 'awaiting');
}
