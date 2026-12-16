/** The backend's one error shape: {"detail": <Arabic message>, "code": <machine code>, ...extra}. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: string;
  /** Seconds to wait, from the Retry-After header (429). */
  readonly retryAfter: number | null;
  /** Everything else in the body, e.g. `fields` on a 422. */
  readonly extra: Record<string, unknown>;

  constructor(status: number, code: string, detail: string, extra: Record<string, unknown> = {}, retryAfter: number | null = null) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.detail = detail;
    this.extra = extra;
    this.retryAfter = retryAfter;
  }

  /** Names of the fields the server rejected (422 `fields`). */
  get fields(): string[] {
    const fields = this.extra['fields'];
    return Array.isArray(fields) ? fields.filter((f): f is string => typeof f === 'string') : [];
  }
}

export const NETWORK_ERROR = 'تعذر الاتصال بالخادم. تحقق من الاتصال وحاول مرة أخرى';
export const UNKNOWN_ERROR = 'حدث خطأ غير متوقع';

/** Marks a request that never got an answer (offline, DNS, reset). */
export class NetworkError extends Error {
  constructor() {
    super(NETWORK_ERROR);
    this.name = 'NetworkError';
  }
}

/** The Arabic text to show for any thrown value: the server's own message when there is one. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.detail;
  if (error instanceof NetworkError) return NETWORK_ERROR;
  return UNKNOWN_ERROR;
}

export function isApiError(error: unknown, code?: string): error is ApiError {
  return error instanceof ApiError && (code === undefined || error.code === code);
}
