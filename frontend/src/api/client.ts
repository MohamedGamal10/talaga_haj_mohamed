import { ApiError, NetworkError, UNKNOWN_ERROR } from './errors';

const CSRF_COOKIE = 'csrf_token';
const CSRF_HEADER = 'X-CSRF-Token';
const SAFE = new Set(['GET', 'HEAD']);
/** Only reads are ever retried: a write that timed out may have been saved. */
const RETRY_STATUSES = new Set([502, 503, 504]);

export interface ClientOptions {
  /** Extra attempts for a read after a network failure or 502/503/504 (never for a write). */
  readRetries?: number;
  retryDelayMs?: number;
}

const options: Required<ClientOptions> = { readRetries: 2, retryDelayMs: 300 };
export function configureClient(next: ClientOptions): void {
  Object.assign(options, next);
}

type Listener = () => void;
const sessionLostListeners = new Set<Listener>();
/** Called when any request other than sign-in answers 401 «not_authenticated» (Session ended or expired). */
export function onSessionLost(listener: Listener): () => void {
  sessionLostListeners.add(listener);
  return () => sessionLostListeners.delete(listener);
}

const passwordChangeListeners = new Set<Listener>();
/** Called when any request answers 403 «must_change_password»: the user must open the change-password screen. */
export function onPasswordChangeRequired(listener: Listener): () => void {
  passwordChangeListeners.add(listener);
  return () => passwordChangeListeners.delete(listener);
}

function readCookie(name: string): string | null {
  for (const part of document.cookie.split('; ')) {
    const [key, ...rest] = part.split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return null;
}

async function csrfToken(): Promise<string> {
  const existing = readCookie(CSRF_COOKIE);
  if (existing) return existing;
  const response = await fetch('/api/auth/csrf', { credentials: 'same-origin' });
  const body = (await response.json()) as { csrf_token: string };
  return readCookie(CSRF_COOKIE) ?? body.csrf_token;
}

async function parseError(response: Response): Promise<ApiError> {
  const retry = Number(response.headers.get('Retry-After'));
  const retryAfter = Number.isFinite(retry) && retry > 0 ? retry : null;
  try {
    const { detail, code, ...extra } = (await response.json()) as Record<string, unknown>;
    return new ApiError(response.status, typeof code === 'string' ? code : 'http_error',
      typeof detail === 'string' ? detail : UNKNOWN_ERROR, extra, retryAfter);
  } catch {
    return new ApiError(response.status, 'http_error', UNKNOWN_ERROR, {}, retryAfter);
  }
}

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

export interface RequestOptions {
  body?: unknown;
  query?: Record<string, string | number | boolean | null | undefined>;
  signal?: AbortSignal;
}

export function buildUrl(path: string, query?: RequestOptions['query']): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

export async function request<T>(method: string, path: string, { body, query, signal }: RequestOptions = {}): Promise<T> {
  const isRead = SAFE.has(method);
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (!isRead) headers[CSRF_HEADER] = await csrfToken();
  const attempts = isRead ? options.readRetries + 1 : 1;

  for (let attempt = 1; ; attempt++) {
    let response: Response;
    try {
      response = await fetch(buildUrl(path, query), {
        method, headers, signal, credentials: 'same-origin', body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (error) {
      if (error instanceof DOMException && error.name === 'AbortError') throw error;
      if (attempt < attempts) { await sleep(options.retryDelayMs); continue; }
      throw new NetworkError();
    }
    if (response.ok) return (response.status === 204 ? undefined : await response.json()) as T;
    if (RETRY_STATUSES.has(response.status) && attempt < attempts) { await sleep(options.retryDelayMs); continue; }
    const error = await parseError(response);
    if (error.status === 401 && error.code === 'not_authenticated' && path !== '/api/auth/me') {
      sessionLostListeners.forEach((listener) => { listener(); });
    }
    if (error.status === 403 && error.code === 'must_change_password') {
      passwordChangeListeners.forEach((listener) => { listener(); });
    }
    throw error;
  }
}

export const api = {
  get: <T>(path: string, o?: RequestOptions) => request<T>('GET', path, o),
  post: <T>(path: string, body?: unknown, o?: RequestOptions) => request<T>('POST', path, { ...o, body }),
  put: <T>(path: string, body?: unknown, o?: RequestOptions) => request<T>('PUT', path, { ...o, body }),
  delete: <T>(path: string, o?: RequestOptions) => request<T>('DELETE', path, o),
};
