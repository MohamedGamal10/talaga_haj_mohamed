import { DirectionProvider, MantineProvider } from '@mantine/core';
import { render } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { MemoryRouter } from 'react-router';
import { App } from '../App';
import type { Role } from '../auth/AuthProvider';
import { theme } from '../theme';
import { server } from './server';

export const TEST_USERS: Record<Role, { id: number; username: string; full_name: string; role: Role; must_change_password: boolean }> = {
  admin: { id: 1, username: 'admin', full_name: 'مدير النظام', role: 'admin', must_change_password: false },
  accountant: { id: 2, username: 'accountant', full_name: 'المحاسب', role: 'accountant', must_change_password: false },
  clerk: { id: 3, username: 'clerk', full_name: 'موظف الإدخال', role: 'clerk', must_change_password: false },
};

/**
 * Seam 1 of spec #36: render the whole app at `url` as `role` (null = not signed in).
 * `/api/auth/me` answers for that role; add every other endpoint with `server.use(...)`.
 */
export function renderAppAs(role: Role | null, url = '/', overrides: Partial<(typeof TEST_USERS)[Role]> = {}) {
  server.use(
    http.get('/api/auth/me', () => role
      ? HttpResponse.json({ ...TEST_USERS[role], ...overrides })
      : HttpResponse.json({ detail: 'يجب تسجيل الدخول أولاً', code: 'not_authenticated' }, { status: 401 })),
    http.get('/api/auth/csrf', () => HttpResponse.json({ csrf_token: 'test-token' })),
  );
  document.cookie = 'csrf_token=test-token; path=/';
  return render(
    <DirectionProvider initialDirection="rtl" detectDirection={false}>
      <MantineProvider theme={theme} forceColorScheme="light">
        <MemoryRouter initialEntries={[url]}>
          <App />
        </MemoryRouter>
      </MantineProvider>
    </DirectionProvider>,
  );
}
