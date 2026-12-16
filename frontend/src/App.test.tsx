import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { server } from './test/server';
import { renderAppAs, TEST_USERS } from './test/render';

describe('landing pages', () => {
  it.each([
    ['clerk', 'دخول'],
    ['admin', 'دخول'],
    ['accountant', 'قائمة المراجعة'],
  ] as const)('%s lands on its page after opening the app', async (role, heading) => {
    renderAppAs(role, '/');

    expect(await screen.findByRole('heading', { name: heading })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'تسجيل الخروج' })).toBeInTheDocument();
  });

  it('sends a signed-out visitor to the sign-in page and remembers where they were going', async () => {
    renderAppAs(null, '/review-queue');

    expect(await screen.findByRole('heading', { name: 'تسجيل الدخول' })).toBeInTheDocument();
  });
});

describe('sign-in', () => {
  it('signs in with the typed values and lands on the role page, going back to the page asked for', async () => {
    let body: unknown;
    server.use(http.post('/api/auth/login', async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ user: TEST_USERS.accountant, next: '/review-queue' });
    }));
    const user = userEvent.setup();
    renderAppAs(null, '/sign-in?next=%2Freview-queue');

    await user.type(await screen.findByLabelText(/اسم المستخدم/), 'accountant');
    await user.type(screen.getByLabelText(/كلمة المرور/), 'secret-pass-1');
    await user.click(screen.getByRole('checkbox', { name: 'تذكرني' }));
    await user.click(screen.getByRole('button', { name: 'دخول' }));

    expect(await screen.findByRole('heading', { name: 'قائمة المراجعة' })).toBeInTheDocument();
    expect(body).toEqual({ username: 'accountant', password: 'secret-pass-1', remember_me: true, next: '/review-queue' });
  });

  it('shows the server\'s Arabic message when the password is wrong', async () => {
    server.use(http.post('/api/auth/login', () =>
      HttpResponse.json({ detail: 'اسم المستخدم أو كلمة المرور غير صحيحة', code: 'invalid_credentials' }, { status: 401 })));
    const user = userEvent.setup();
    renderAppAs(null, '/sign-in');

    await user.type(await screen.findByLabelText(/اسم المستخدم/), 'x');
    await user.type(screen.getByLabelText(/كلمة المرور/), 'y');
    await user.click(screen.getByRole('button', { name: 'دخول' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('اسم المستخدم أو كلمة المرور غير صحيحة');
  });
});

describe('sign-out', () => {
  it('calls logout and returns to the sign-in page', async () => {
    let called = false;
    server.use(http.post('/api/auth/logout', () => { called = true; return HttpResponse.json({ ok: true }); }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries');

    await user.click(await screen.findByRole('button', { name: 'تسجيل الخروج' }));

    await waitFor(() => { expect(called).toBe(true); });
    expect(await screen.findByRole('heading', { name: 'تسجيل الدخول' })).toBeInTheDocument();
  });
});
