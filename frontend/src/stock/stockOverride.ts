import { ApiError } from '../api/errors';
import { formatNumber } from '../format';

export interface StockFigures { weight: number; sacks: number }

export interface StockRefusal {
  /** The server's own Arabic message. */
  message: string;
  /** Present only when the server sent figures (it does so only for who may view stock: never a clerk). */
  figures: StockFigures | null;
}

/** Reads a 409 `insufficient_stock`; null for any other error. The figures are whatever the server put in the body, nothing else. */
export function stockRefusal(error: unknown): StockRefusal | null {
  if (!(error instanceof ApiError) || error.status !== 409 || error.code !== 'insufficient_stock') return null;
  const weight = error.extra['available_weight'];
  const sacks = error.extra['available_sacks'];
  const figures = typeof weight === 'number' && typeof sacks === 'number' ? { weight, sacks } : null;
  return { message: error.detail, figures };
}

/** «المتاح: ٥٠٠ كجم و ١٠ أكياس». */
export function availableText(figures: StockFigures): string {
  return `المتاح: ${formatNumber(figures.weight)} كجم و ${formatNumber(figures.sacks)} أكياس`;
}

export interface RefusalHandlers {
  /** Only the Admin may override: the server refuses `override_stock` from anyone else. */
  isAdmin: boolean;
  /** Opens the Admin's override dialog. */
  ask: (refusal: StockRefusal & { figures: StockFigures }) => void;
  /** Puts a message under the weight field. */
  weightError: (message: string) => void;
}

/**
 * What each role sees for the same 409 `insufficient_stock`, driven by what the server sent:
 * with figures, the Admin gets the override dialog and the Accountant the figures under the weight field;
 * without figures (a Data entry clerk) nothing is handled here, so the caller shows the server's message only.
 * Returns true when it handled the error.
 */
export function reactToRefusal(error: unknown, { isAdmin, ask, weightError }: RefusalHandlers): boolean {
  const refusal = stockRefusal(error);
  if (!refusal?.figures) return false;
  if (isAdmin) ask({ ...refusal, figures: refusal.figures });
  else weightError(`${refusal.message}. ${availableText(refusal.figures)}`);
  return true;
}
