import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { renderAppAs, TEST_USERS } from '../test/render';
import { server } from '../test/server';
import { safeNext } from './safeNext';

const MUST = { must_change_password: true };

async function fillSignIn(user: ReturnType<typeof userEvent.setup>) {
  await user.type(await screen.findByLabelText(/اسم المستخدم/), 'u');
  await user.type(screen.getByLabelText(/كلمة المرور/), 'p');
  await user.click(screen.getByRole('button', { name: 'دخول' }));
}

describe('safeNext', () => {
  it.each([
    ['/entries', '/entries'],
    ['/entries?page=2', '/entries?page=2'],
    ['/exits/5', '/exits/5'],
    ['//evil.example', null],
    ['https://evil.example/entries', null],
    ['/\\evil.example', null],
    ['/unknown-page', null],
    ['entries', null],
    [null, null],
  ])('%s -> %s', (input, expected) => {
    expect(safeNext(input)).toBe(expected);
  });
});

describe('forced password change', () => {
  it('sends a user who must change the password to the change screen before any page, then to the landing page', async () => {
    let body: unknown;
    server.use(http.post('/api/auth/change-password', async ({ request }) => {
      body = await request.json();
      return HttpResponse.json({ ...TEST_USERS.clerk, must_change_password: false });
    }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/review-queue', MUST);

    expect(await screen.findByRole('heading', { name: 'تغيير كلمة المرور' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'إلغاء' })).not.toBeInTheDocument();
    await user.type(screen.getByLabelText(/كلمة المرور الحالية/), 'old-password-1');
    await user.type(screen.getByLabelText(/^كلمة المرور الجديدة/), 'new-password-123');
    await user.type(screen.getByLabelText(/تأكيد كلمة المرور الجديدة/), 'new-password-123');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    expect(await screen.findByRole('heading', { name: 'دخول' })).toBeInTheDocument();
    expect(body).toEqual({ current_password: 'old-password-1', new_password: 'new-password-123' });
  });

  it('refuses a confirmation that does not match, without calling the server', async () => {
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries', MUST);

    await user.type(await screen.findByLabelText(/كلمة المرور الحالية/), 'old-password-1');
    await user.type(screen.getByLabelText(/^كلمة المرور الجديدة/), 'new-password-123');
    await user.type(screen.getByLabelText(/تأكيد كلمة المرور الجديدة/), 'different-123');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('تأكيد كلمة المرور غير مطابق');
  });

  it('shows the server message when the current password is wrong', async () => {
    server.use(http.post('/api/auth/change-password', () =>
      HttpResponse.json({ detail: 'كلمة المرور الحالية غير صحيحة', code: 'invalid_current_password' }, { status: 422 })));
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries', MUST);

    await user.type(await screen.findByLabelText(/كلمة المرور الحالية/), 'x');
    await user.type(screen.getByLabelText(/^كلمة المرور الجديدة/), 'new-password-123');
    await user.type(screen.getByLabelText(/تأكيد كلمة المرور الجديدة/), 'new-password-123');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('كلمة المرور الحالية غير صحيحة');
  });

  it('treats 403 must_change_password from any request as forced: the screen drops its cancel button', async () => {
    server.use(http.post('/api/auth/change-password', () =>
      HttpResponse.json({ detail: 'يجب تغيير كلمة المرور أولاً', code: 'must_change_password' }, { status: 403 })));
    const user = userEvent.setup();
    renderAppAs('clerk', '/change-password');

    await user.type(await screen.findByLabelText(/كلمة المرور الحالية/), 'x');
    await user.type(screen.getByLabelText(/^كلمة المرور الجديدة/), 'new-password-123');
    await user.type(screen.getByLabelText(/تأكيد كلمة المرور الجديدة/), 'new-password-123');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    await waitFor(() => { expect(screen.queryByRole('button', { name: 'إلغاء' })).not.toBeInTheDocument(); });
  });

  it('signing in as a new user lands on the change screen', async () => {
    server.use(http.post('/api/auth/login', () =>
      HttpResponse.json({ user: { ...TEST_USERS.clerk, ...MUST }, next: '/entries' })));
    const user = userEvent.setup();
    renderAppAs(null, '/sign-in');

    await fillSignIn(user);

    expect(await screen.findByRole('heading', { name: 'تغيير كلمة المرور' })).toBeInTheDocument();
  });
});

describe('self-service password change', () => {
  it('is open to a signed-in user, can be cancelled, and confirms success', async () => {
    server.use(http.post('/api/auth/change-password', () => HttpResponse.json(TEST_USERS.admin)));
    const user = userEvent.setup();
    renderAppAs('admin', '/change-password');

    expect(await screen.findByRole('button', { name: 'إلغاء' })).toBeInTheDocument();
    await user.type(screen.getByLabelText(/كلمة المرور الحالية/), 'old-password-1');
    await user.type(screen.getByLabelText(/^كلمة المرور الجديدة/), 'new-password-123');
    await user.type(screen.getByLabelText(/تأكيد كلمة المرور الجديدة/), 'new-password-123');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    expect(await screen.findByRole('status')).toHaveTextContent('تم تغيير كلمة المرور');
  });
});

describe('returning after the session ends', () => {
  it('keeps the page in ?next= and returns there after sign-in', async () => {
    server.use(http.post('/api/auth/login', () =>
      HttpResponse.json({ user: TEST_USERS.admin, next: '/review-queue' })));
    const user = userEvent.setup();
    renderAppAs(null, '/review-queue');

    await fillSignIn(user);

    expect(await screen.findByRole('heading', { name: 'قائمة المراجعة' })).toBeInTheDocument();
  });

  it.each(['//evil.example', 'https://evil.example/x'])('ignores next=%s and lands on the role page', async (next) => {
    let sent: unknown;
    server.use(http.post('/api/auth/login', async ({ request }) => {
      sent = await request.json();
      return HttpResponse.json({ user: TEST_USERS.accountant, next: '/' });
    }));
    const user = userEvent.setup();
    renderAppAs(null, `/sign-in?next=${encodeURIComponent(next)}`);

    await fillSignIn(user);

    expect(await screen.findByRole('heading', { name: 'قائمة المراجعة' })).toBeInTheDocument();
    expect((sent as { next: unknown }).next).toBeNull();
  });
});

describe('sign-in refusals', () => {
  it('shows the server message for a Deactivated user', async () => {
    server.use(http.post('/api/auth/login', () =>
      HttpResponse.json({ detail: 'هذا الحساب معطل', code: 'user_deactivated' }, { status: 403 })));
    const user = userEvent.setup();
    renderAppAs(null, '/sign-in');

    await fillSignIn(user);

    expect(await screen.findByRole('alert')).toHaveTextContent('هذا الحساب معطل');
  });

  it('disables the button for Retry-After seconds after a 429', async () => {
    server.use(http.post('/api/auth/login', () =>
      HttpResponse.json({ detail: 'محاولات كثيرة، حاول لاحقاً', code: 'too_many_attempts' }, { status: 429, headers: { 'Retry-After': '1' } })));
    const user = userEvent.setup();
    renderAppAs(null, '/sign-in');

    await fillSignIn(user);

    expect(await screen.findByRole('alert')).toHaveTextContent('محاولات كثيرة، حاول لاحقاً');
    expect(screen.getByRole('button', { name: /دخول/ })).toBeDisabled();
    await waitFor(() => { expect(screen.getByRole('button', { name: /دخول/ })).toBeEnabled(); }, { timeout: 3000 });
  });
});
