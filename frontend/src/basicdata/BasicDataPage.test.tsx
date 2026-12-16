import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';

const page = (items: object[]) => HttpResponse.json({ items, total: items.length, page: 1, page_size: 200 });
const sellers = [{ id: 1, name: 'أحمد علي', phone: '01012345678' }, { id: 2, name: 'محمود سالم', phone: null }];

function serve() {
  const calls: string[] = [];
  server.use(
    http.get('/api/sellers', () => page(sellers)),
    http.get('/api/buyers', () => page([{ id: 5, name: 'تاجر أول', phone: null }])),
    http.get('/api/potato-types', () => page([{ id: 1, name: 'سبونتا' }])),
  );
  return calls;
}

describe('Basic data page', () => {
  it('sends a clerk away from the page and has no menu item for them', async () => {
    serve();
    renderAppAs('clerk', '/basic-data');
    await waitFor(() => { expect(screen.queryByRole('tab', { name: 'البائعين' })).not.toBeInTheDocument(); });
    expect(screen.queryByText('البيانات الأساسية')).not.toBeInTheDocument();
  });

  it('shows three tabs and the Sellers with Arabic-digit phones, and searches by name', async () => {
    serve();
    const user = userEvent.setup();
    renderAppAs('accountant', '/basic-data');
    expect(await screen.findByRole('tab', { name: 'المشترين' })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: 'الأنواع' })).toBeInTheDocument();
    expect(await screen.findByText('أحمد علي')).toBeInTheDocument();
    expect(screen.getByText('٠١٠١٢٣٤٥٦٧٨')).toBeInTheDocument();
    await user.type(screen.getByLabelText('بحث في البائعين'), 'محمود');
    expect(screen.queryByText('أحمد علي')).not.toBeInTheDocument();
    expect(screen.getByText('محمود سالم')).toBeInTheDocument();
  });

  it('adds a Seller after the duplicate question is answered «نعم»', async () => {
    serve();
    let posted: unknown = null;
    server.use(
      http.get('/api/sellers/name-check', () => HttpResponse.json({ duplicate: true, matches: [sellers[0]] })),
      http.post('/api/sellers', async ({ request }) => { posted = await request.json(); return HttpResponse.json({ id: 9, name: 'أحمد علي', phone: null, duplicate_name: true, same_name_ids: [1] }, { status: 201 }); }),
    );
    const user = userEvent.setup();
    renderAppAs('accountant', '/basic-data');
    await user.click(await screen.findByRole('button', { name: 'إضافة بائع' }));
    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await user.type(within(dialog).getByLabelText(/الاسم/), 'أحمد علي');
    await user.click(within(dialog).getByRole('button', { name: 'حفظ' }));
    expect(await screen.findByText('يوجد بائع بنفس الاسم، هل تريد المتابعة؟')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'نعم' }));
    await waitFor(() => { expect(posted).toEqual({ name: 'أحمد علي', phone: null }); });
  });

  it('shows the server refusal for a duplicate Potato type and keeps the form', async () => {
    serve();
    server.use(http.post('/api/potato-types', () => HttpResponse.json({ detail: 'هذا النوع موجود بالفعل بنفس الاسم', code: 'duplicate_name' }, { status: 409 })));
    const user = userEvent.setup();
    renderAppAs('admin', '/basic-data?tab=potato_type');
    await user.click(await screen.findByRole('button', { name: 'إضافة نوع' }));
    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    expect(within(dialog).queryByLabelText('رقم الهاتف')).not.toBeInTheDocument();
    await user.type(within(dialog).getByLabelText(/الاسم/), 'سبونتا');
    await user.click(within(dialog).getByRole('button', { name: 'حفظ' }));
    expect(await within(dialog).findByText('هذا النوع موجود بالفعل بنفس الاسم')).toBeInTheDocument();
  });

  it('deletes an unused Buyer, and shows the server message for a used one', async () => {
    serve();
    let n = 0;
    server.use(http.delete('/api/buyers/5', () => {
      n += 1;
      return n === 1 ? HttpResponse.json({ detail: 'لا يمكن حذف المشتري لأنه مستخدم في حركات خروج', code: 'in_use' }, { status: 409 }) : new HttpResponse(null, { status: 204 });
    }));
    const user = userEvent.setup();
    renderAppAs('accountant', '/basic-data?tab=buyer');
    await screen.findByText('تاجر أول');
    await user.click(screen.getByRole('button', { name: 'خيارات' }));
    await user.click(await screen.findByRole('menuitem', { name: 'حذف', hidden: true }));
    const confirm = await screen.findByRole('dialog');
    await user.click(within(confirm).getByRole('button', { name: 'حذف' }));
    expect(await within(confirm).findByText('لا يمكن حذف المشتري لأنه مستخدم في حركات خروج')).toBeInTheDocument();
    await user.click(within(confirm).getByRole('button', { name: 'حذف' }));
    await waitFor(() => { expect(screen.queryByRole('dialog')).not.toBeInTheDocument(); });
  });

  it('lists every Seller when there are more than 200 (two pages), in the list and in a form dropdown', async () => {
    const all = Array.from({ length: 201 }, (_, i) => ({ id: i + 1, name: i === 200 ? 'بائع أخير' : `بائع ${String(i + 1)}`, phone: null }));
    const pages: string[] = [];
    server.use(
      http.get('/api/sellers', ({ request }) => {
        const q = new URL(request.url).searchParams;
        const n = Number(q.get('page') ?? 1);
        pages.push(String(n));
        return HttpResponse.json({ items: all.slice((n - 1) * 200, n * 200), total: 201, page: n, page_size: 200 });
      }),
      http.get('/api/buyers', () => page([])),
      http.get('/api/potato-types', () => page([{ id: 1, name: 'سبونتا' }])),
      http.get('/api/entries', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 })),
    );
    const user = userEvent.setup();
    const { unmount } = renderAppAs('accountant', '/basic-data');
    expect(await screen.findByText('بائع أخير')).toBeInTheDocument();
    expect(pages).toEqual(['1', '2']);
    unmount();

    renderAppAs('admin', '/entries');
    await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await user.type(within(dialog).getByRole('combobox', { name: /البائع/ }), 'بائع أخير');
    expect(await screen.findByText('بائع أخير', { selector: '[role=option] *' })).toBeInTheDocument();
  });
});
