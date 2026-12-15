import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { server } from '../test/server';
import { api, configureClient, onSessionLost } from './client';
import { ApiError, errorMessage, NETWORK_ERROR, NetworkError } from './errors';

beforeEach(() => { configureClient({ readRetries: 2, retryDelayMs: 0 }); });

describe('CSRF', () => {
  it('fetches a token first and sends it in X-CSRF-Token on every write', async () => {
    let seen: string | null = null;
    server.use(
      http.get('/api/auth/csrf', () => HttpResponse.json({ csrf_token: 'tok-1' }, { headers: { 'Set-Cookie': 'csrf_token=tok-1; Path=/' } })),
      http.post('/api/things', ({ request }) => { seen = request.headers.get('X-CSRF-Token'); return HttpResponse.json({ ok: true }); }),
    );

    await api.post('/api/things', { a: 1 });

    expect(seen).toBe('tok-1');
  });

  it('does not send the header on a read', async () => {
    let header: string | null = 'unset';
    server.use(http.get('/api/things', ({ request }) => { header = request.headers.get('X-CSRF-Token'); return HttpResponse.json([]); }));

    await api.get('/api/things');

    expect(header).toBeNull();
  });
});

describe('errors', () => {
  it('turns the {detail, code, ...} shape into an ApiError with the Arabic message', async () => {
    server.use(http.get('/api/x', () => HttpResponse.json({ detail: 'الوزن يجب أن يكون أكبر من صفر', code: 'validation_error', fields: ['weight'] }, { status: 422 })));

    const error = await api.get('/api/x').catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 422, code: 'validation_error', detail: 'الوزن يجب أن يكون أكبر من صفر', fields: ['weight'] });
    expect(errorMessage(error)).toBe('الوزن يجب أن يكون أكبر من صفر');
  });

  it('keeps Retry-After on a 429', async () => {
    server.use(http.get('/api/x', () => HttpResponse.json({ detail: 'محاولات كثيرة', code: 'too_many_attempts' }, { status: 429, headers: { 'Retry-After': '42' } })));

    const error = await api.get('/api/x').catch((e: unknown) => e);

    expect(error).toMatchObject({ code: 'too_many_attempts', retryAfter: 42 });
  });

  it('gives an Arabic message when the network is down', async () => {
    server.use(http.get('/api/x', () => HttpResponse.error()));

    const error = await api.get('/api/x').catch((e: unknown) => e);

    expect(error).toBeInstanceOf(NetworkError);
    expect(errorMessage(error)).toBe(NETWORK_ERROR);
  });

  it('announces a lost Session on 401 not_authenticated', async () => {
    server.use(http.get('/api/x', () => HttpResponse.json({ detail: 'يجب تسجيل الدخول أولاً', code: 'not_authenticated' }, { status: 401 })));
    const lost = vi.fn();
    const off = onSessionLost(lost);

    await api.get('/api/x').catch(() => undefined);
    off();

    expect(lost).toHaveBeenCalledOnce();
  });
});

describe('retry policy: reads retry, writes never', () => {
  it('retries a read that failed with 503 and returns the later answer', async () => {
    let calls = 0;
    server.use(http.get('/api/x', () => (++calls < 3 ? new HttpResponse(null, { status: 503 }) : HttpResponse.json({ n: calls }))));

    expect(await api.get('/api/x')).toEqual({ n: 3 });
  });

  it('never retries a write, even on 503 or a dropped connection', async () => {
    let calls = 0;
    document.cookie = 'csrf_token=t; path=/';
    server.use(http.post('/api/x', () => { calls++; return new HttpResponse(null, { status: 503 }); }));
    await api.post('/api/x', {}).catch(() => undefined);
    server.use(http.post('/api/x', () => { calls++; return HttpResponse.error(); }));
    await api.post('/api/x', {}).catch(() => undefined);

    expect(calls).toBe(2);
  });
});
