import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';

let sellers: { id: number; name: string; phone: string | null }[];
let types: { id: number; name: string }[];
let posts: { path: string; body: unknown }[];

beforeEach(() => {
  localStorage.clear();
  sellers = [{ id: 1, name: 'أحمد علي', phone: '0100' }];
  types = [{ id: 1, name: 'سبونتا' }];
  posts = [];
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: sellers, total: sellers.length, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: types, total: types.length, page: 1, page_size: 200 })),
    http.get('/api/entries', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 })),
    http.get('/api/sellers/name-check', ({ request }) => {
      const name = new URL(request.url).searchParams.get('name');
      const matches = sellers.filter((s) => s.name === name);
      return HttpResponse.json({ duplicate: matches.length > 0, matches });
    }),
    http.post('/api/sellers', async ({ request }) => {
      const body = (await request.json()) as { name: string };
      posts.push({ path: '/api/sellers', body });
      const row = { id: 7, name: body.name, phone: null };
      sellers = [...sellers, row];
      return HttpResponse.json({ ...row, duplicate_name: false, same_name_ids: [] }, { status: 201 });
    }),
    http.post('/api/potato-types', async ({ request }) => {
      const body = (await request.json()) as { name: string };
      posts.push({ path: '/api/potato-types', body });
      if (body.name.includes('سبونته')) return HttpResponse.json({ detail: 'هذا النوع موجود بالفعل بنفس الاسم', code: 'duplicate_name' }, { status: 409 });
      types = [...types, { id: 8, name: body.name }];
      return HttpResponse.json({ id: 8, name: body.name }, { status: 201 });
    }),
  );
});

async function open(role: 'clerk' | 'admin' = 'clerk') {
  const user = userEvent.setup();
  renderAppAs(role, '/entries');
  await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
  const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
  return { user, form };
}

describe('Add from inside a form', () => {
  it('a new Seller and a new Potato type are added from the Entry form and stay selected', async () => {
    const { user, form } = await open();
    await user.click(within(form).getByRole('combobox', { name: /البائع/ }));
    await user.type(within(form).getByRole('combobox', { name: /البائع/ }), 'سعيد');
    await user.click(await screen.findByText('إضافة "سعيد" جديد', { selector: '[role=option] *' }));
    await within(form).findByDisplayValue('سعيد');
    expect(posts).toEqual([{ path: '/api/sellers', body: { name: 'سعيد' } }]);

    await user.type(within(form).getByRole('combobox', { name: /النوع/ }), 'كارا');
    await user.click(await screen.findByText('إضافة "كارا" جديد', { selector: '[role=option] *' }));
    await within(form).findByDisplayValue('كارا');
    expect(posts).toHaveLength(2);
  });

  it('no add option for a Potato type already in the list', async () => {
    const { user, form } = await open();
    await user.type(within(form).getByRole('combobox', { name: /النوع/ }), 'سبونتا');
    expect(screen.queryByText(/إضافة/, { selector: '[role=option] *' })).not.toBeInTheDocument();
  });

  it('a Seller with the same name as one in the list can still be added, after the question', async () => {
    const { user, form } = await open();
    await user.type(within(form).getByRole('combobox', { name: /البائع/ }), 'أحمد علي');
    await user.click(await screen.findByText('إضافة "أحمد علي" جديد', { selector: '[role=option] *' }));
    expect(await screen.findByText('يوجد بائع بنفس الاسم، هل تريد المتابعة؟')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'نعم' }));
    await vi.waitFor(() => { expect(posts).toEqual([{ path: '/api/sellers', body: { name: 'أحمد علي' } }]); });
  });

  it('a duplicate Seller name asks first; «لا» adds nothing', async () => {
    sellers = [...sellers, { id: 2, name: 'أحمد', phone: null }];
    const { user, form } = await open();
    // 'أحمد' exists exactly, so type a name the check reports as taken but the list does not show: use a trailing variant
    server.use(http.get('/api/sellers/name-check', () => HttpResponse.json({ duplicate: true, matches: [{ id: 1, name: 'أحمد علي', phone: '0100' }] })));
    await user.type(within(form).getByRole('combobox', { name: /البائع/ }), 'احمد على');
    await user.click(await screen.findByText('إضافة "احمد على" جديد', { selector: '[role=option] *' }));
    expect(await screen.findByText('يوجد بائع بنفس الاسم، هل تريد المتابعة؟')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'لا' }));
    expect(posts).toEqual([]);
  });

  it('«نعم» on the duplicate prompt saves and selects', async () => {
    const { user, form } = await open('admin');
    server.use(http.get('/api/sellers/name-check', () => HttpResponse.json({ duplicate: true, matches: [{ id: 1, name: 'أحمد علي', phone: null }] })));
    await user.type(within(form).getByRole('combobox', { name: /البائع/ }), 'احمد');
    await user.click(await screen.findByText('إضافة "احمد" جديد', { selector: '[role=option] *' }));
    await user.click(await screen.findByRole('button', { name: 'نعم' }));
    await within(form).findByDisplayValue('احمد');
    expect(posts).toEqual([{ path: '/api/sellers', body: { name: 'احمد' } }]);
  });

  it('a Potato type spelled like an existing one shows the server refusal', async () => {
    const { user, form } = await open();
    await user.type(within(form).getByRole('combobox', { name: /النوع/ }), 'سبونته');
    await user.click(await screen.findByText('إضافة "سبونته" جديد', { selector: '[role=option] *' }));
    expect(await within(form).findByText('هذا النوع موجود بالفعل بنفس الاسم')).toBeInTheDocument();
  });
});
