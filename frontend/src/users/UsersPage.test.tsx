import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';

const user = (id: number, extra = {}) => ({
  id, full_name: `مستخدم ${String(id)}`, username: `u${String(id)}`, role: 'clerk', must_change_password: false, deactivated: false, ...extra,
});

function serve(items: object[]) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  const record = (method: string) => async ({ request }: { request: Request }) => {
    calls.push({ method, path: new URL(request.url).pathname, body: await request.json().catch(() => null) });
    return undefined;
  };
  server.use(
    http.get('/api/users', () => HttpResponse.json({ items, total: items.length, page: 1, page_size: 50 })),
    http.post('/api/users', async (c) => { await record('POST')(c); return HttpResponse.json(user(9), { status: 201 }); }),
    http.put('/api/users/:id', async (c) => { await record('PUT')(c); return HttpResponse.json(user(1)); }),
    http.post('/api/users/:id/reset-password', async (c) => { await record('POST')(c); return new HttpResponse(null, { status: 204 }); }),
  );
  return calls;
}

describe('Users page', () => {
  it('lists name, username and role, with a «موقوف» chip for a deactivated user', async () => {
    serve([user(1, { role: 'admin' }), user(2, { deactivated: true })]);
    renderAppAs('admin', '/users');
    const cards = await screen.findAllByRole('listitem') as [HTMLElement, HTMLElement];
    expect(within(cards[0]).getByText('مستخدم 1')).toBeInTheDocument();
    expect(within(cards[0]).getByText('u1')).toBeInTheDocument();
    expect(within(cards[0]).getByText('مدير النظام')).toBeInTheDocument();
    expect(within(cards[0]).queryByText('موقوف')).not.toBeInTheDocument();
    expect(within(cards[1]).getByText('موقوف')).toBeInTheDocument();
  });

  it('offers no delete anywhere', async () => {
    serve([user(2)]);
    renderAppAs('admin', '/users');
    await userEvent.setup().click(await screen.findByRole('button', { name: 'خيارات' }));
    const items = (await screen.findAllByRole('menuitem', { hidden: true })).map((i) => i.textContent);
    expect(items).toEqual(['تعديل', 'إعادة تعيين كلمة المرور', 'إيقاف']);
  });

  it('creates a user with a temporary password', async () => {
    const calls = serve([]);
    const u = userEvent.setup();
    renderAppAs('admin', '/users');
    await u.click(await screen.findByRole('button', { name: 'إضافة مستخدم' }));
    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await u.type(within(dialog).getByLabelText(/^الاسم/), 'سالم');
    await u.type(within(dialog).getByLabelText(/اسم المستخدم/), 'salem');
    await u.click(within(dialog).getByRole('combobox', { name: /الدور/ }));
    await u.click(await screen.findByText('مدخل بيانات', { selector: '[role=option] *' }));
    await u.type(within(dialog).getByLabelText(/كلمة مرور مؤقتة/), 'short');
    await u.click(within(dialog).getByRole('button', { name: 'حفظ' }));
    expect(await within(dialog).findByText(/قصيرة جداً/)).toBeInTheDocument();
    expect(calls).toHaveLength(0);
    await u.type(within(dialog).getByLabelText(/كلمة مرور مؤقتة/), 'long-enough');
    await u.click(within(dialog).getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(calls).toHaveLength(1); });
    expect(calls[0]).toMatchObject({ method: 'POST', path: '/api/users', body: { full_name: 'سالم', username: 'salem', role: 'clerk', password: 'shortlong-enough' } });
  });

  it('shows the server refusal when deactivating yourself', async () => {
    serve([user(1, { role: 'admin' })]);
    server.use(http.post('/api/users/1/deactivate', () => HttpResponse.json({ detail: 'لا يمكنك إيقاف حسابك بنفسك', code: 'deactivate_self' }, { status: 409 })));
    const u = userEvent.setup();
    renderAppAs('admin', '/users');
    await u.click(await screen.findByRole('button', { name: 'خيارات' }));
    await u.click(await screen.findByRole('menuitem', { name: 'إيقاف', hidden: true }));
    await u.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'إيقاف' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('لا يمكنك إيقاف حسابك بنفسك');
  });

  it('reactivates a deactivated user without asking', async () => {
    serve([user(2, { deactivated: true })]);
    let hit = false;
    server.use(http.post('/api/users/2/reactivate', () => { hit = true; return HttpResponse.json(user(2)); }));
    const u = userEvent.setup();
    renderAppAs('admin', '/users');
    await u.click(await screen.findByRole('button', { name: 'خيارات' }));
    await u.click(await screen.findByRole('menuitem', { name: 'إعادة التفعيل', hidden: true }));
    await waitFor(() => { expect(hit).toBe(true); });
  });

  it('resets a password with a typed temporary one', async () => {
    const calls = serve([user(2)]);
    const u = userEvent.setup();
    renderAppAs('admin', '/users');
    await u.click(await screen.findByRole('button', { name: 'خيارات' }));
    await u.click(await screen.findByRole('menuitem', { name: 'إعادة تعيين كلمة المرور', hidden: true }));
    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await u.type(within(dialog).getByLabelText(/كلمة مرور مؤقتة/), 'temp-pass-123');
    await u.click(within(dialog).getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(calls).toHaveLength(1); });
    expect(calls[0]).toMatchObject({ path: '/api/users/2/reset-password', body: { new_password: 'temp-pass-123' } });
  });

  it('edits name and role, sending the unchanged username', async () => {
    const calls = serve([user(2)]);
    const u = userEvent.setup();
    renderAppAs('admin', '/users');
    await u.click(await screen.findByRole('button', { name: 'خيارات' }));
    await u.click(await screen.findByRole('menuitem', { name: 'تعديل', hidden: true }));
    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    const name = within(dialog).getByLabelText(/^الاسم/);
    await u.clear(name);
    await u.type(name, 'اسم جديد');
    await u.click(within(dialog).getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(calls).toHaveLength(1); });
    expect(calls[0]).toMatchObject({ method: 'PUT', path: '/api/users/2', body: { full_name: 'اسم جديد', username: 'u2', role: 'clerk' } });
  });
});

describe('who reaches the page', () => {
  it.each(['accountant', 'clerk'] as const)('sends a %s away and never asks for users', async (role) => {
    let asked = false;
    server.use(http.get('/api/users', () => { asked = true; return HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 }); }));
    renderAppAs(role, '/users');
    await screen.findByRole('heading', { level: 1 });
    expect(screen.queryByRole('heading', { name: 'المستخدمون' })).not.toBeInTheDocument();
    expect(asked).toBe(false);
  });
});
