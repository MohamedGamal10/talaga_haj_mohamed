import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';
import { liveTotal } from './ExitForm';

const named = (list: string[]) => list.map((name, i) => ({ id: i + 1, name, phone: null }));
const exit = (id: number, extra = {}) => ({
  id, version: 1, buyer_id: 1, buyer_name: 'شركة النور', seller_id: 1, seller_name: 'أحمد علي', potato_type_id: 1,
  potato_type_name: 'سبونتا', weight: 100, sacks_count: 10, chamber_number: 3, date: '2026-03-07', notes: null,
  review_status: 'awaiting', created_by: 3, ...extra,
});
const MONEY = /سعر|الإجمالي|جنيه|المخزون|المتاح/;

function serve(items: object[] = [exit(1)]) {
  const writes: { method: string; path: string; body: unknown }[] = [];
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: named(['أحمد علي']), total: 1, page: 1, page_size: 200 })),
    http.get('/api/buyers', () => HttpResponse.json({ items: named(['شركة النور']), total: 1, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: [{ id: 1, name: 'سبونتا' }], total: 1, page: 1, page_size: 200 })),
    http.get('/api/exits', () => HttpResponse.json({ items, total: items.length, page: 1, page_size: 50 })),
    http.get('/api/review-queue/count', () => HttpResponse.json({ count: 0 })),
  );
  return writes;
}
function record(writes: ReturnType<typeof serve>, method: 'post' | 'put' | 'delete', path: string, respond: (body: unknown) => Response) {
  server.use(http[method](path, async ({ request }) => {
    const body = method === 'delete' ? undefined : await request.json();
    writes.push({ method, path, body });
    return respond(body);
  }));
}
async function pick(user: ReturnType<typeof userEvent.setup>, label: string, option: string) {
  await user.click(screen.getByRole('combobox', { name: new RegExp(label) }));
  await user.click(await screen.findByText(option, { selector: '[role=option] *' }));
}
async function fill(user: ReturnType<typeof userEvent.setup>, form: HTMLElement) {
  await pick(user, 'المشتري', 'شركة النور');
  await pick(user, 'البائع', 'أحمد علي');
  await pick(user, 'النوع', 'سبونتا');
  await user.type(within(form).getByLabelText(/العنبر/), '٣');
  await user.type(within(form).getByLabelText(/الوزن/), '١٠٠');
  await user.type(within(form).getByLabelText(/الأكياس/), '10');
}

beforeEach(() => { localStorage.clear(); });

describe('liveTotal', () => {
  it('multiplies weight by price, 2 decimals, Arabic digits, and is empty until both are valid', () => {
    expect(liveTotal('١٠٠', '٤٫٥')).toBe('٤٥٠٫٠٠');
    expect(liveTotal('3', '0.125')).toBe('٠٫٣٨');
    expect(liveTotal('', '5')).toBeNull();
    expect(liveTotal('10', 'x')).toBeNull();
    expect(liveTotal('10', '0')).toBeNull();
  });
});

describe('Exit form for a clerk', () => {
  it('has no price field, no total and no stock figure; sends no price', async () => {
    const writes = serve();
    record(writes, 'post', '/api/exits', (b) => HttpResponse.json(exit(9, b as object), { status: 201 }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits');
    await user.click(await screen.findByRole('button', { name: 'إضافة خروج' }));
    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await fill(user, form);

    expect(within(form).queryByLabelText(/سعر/)).not.toBeInTheDocument();
    expect(form.textContent).not.toMatch(MONEY);
    await user.click(within(form).getByRole('button', { name: 'حفظ' }));
    expect(await screen.findByText('تم الحفظ')).toBeInTheDocument();
    expect(writes).toHaveLength(1);
    expect(writes[0]?.body).not.toHaveProperty('price_per_unit');
    expect(writes[0]?.body).toMatchObject({ buyer_id: 1, seller_id: 1, potato_type_id: 1, chamber_number: 3, weight: 100, sacks_count: 10 });
    expect(form.textContent).not.toMatch(MONEY);
  });

  it('shows only the server message when the Exit is over stock, with no figures', async () => {
    const writes = serve();
    record(writes, 'post', '/api/exits', () => HttpResponse.json({ detail: 'الكمية المطلوبة أكبر من المخزون المتاح', code: 'insufficient_stock' }, { status: 409 }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits');
    await user.click(await screen.findByRole('button', { name: 'إضافة خروج' }));
    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await fill(user, form);
    await user.click(within(form).getByRole('button', { name: 'حفظ' }));
    expect(await within(form).findByText('الكمية المطلوبة أكبر من المخزون المتاح')).toBeInTheDocument();
    expect(form.textContent).not.toMatch(/[٠-٩]{3,}\s*(كجم|كيلو)/);
    expect(within(form).queryByText('تم الحفظ')).not.toBeInTheDocument();
  });
});

describe('Exit form for staff', () => {
  it.each(['accountant', 'admin'] as const)('%s must give a price, sees the live total, and sends the price as a number', async (role) => {
    const writes = serve();
    record(writes, 'post', '/api/exits', (b) => HttpResponse.json(exit(9, { ...(b as object), review_status: 'none', price_per_unit: '4.50', total_price: '450.00' }), { status: 201 }));
    const user = userEvent.setup();
    renderAppAs(role, '/exits');
    await user.click(await screen.findByRole('button', { name: 'إضافة خروج' }));
    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await fill(user, form);

    await user.click(within(form).getByRole('button', { name: 'حفظ' }));
    expect(await within(form).findByText('السعر يجب أن يكون أكبر من صفر')).toBeInTheDocument();
    expect(writes).toHaveLength(0);

    await user.type(within(form).getByLabelText(/سعر الكيلو/), '٤٫٥');
    expect(await within(form).findByText('الإجمالي: ٤٥٠٫٠٠ جنيه')).toBeInTheDocument();
    await user.click(within(form).getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(writes).toHaveLength(1); });
    expect(writes[0]?.body).toMatchObject({ price_per_unit: 4.5, weight: 100 });
  });

  it('puts the server 422 price_required under the price field', async () => {
    const writes = serve([exit(1, { review_status: 'none', price_per_unit: '4.50', total_price: '450.00' })]);
    record(writes, 'put', '/api/exits/1', () => HttpResponse.json({ detail: 'السعر مطلوب', code: 'price_required', fields: ['price_per_unit'] }, { status: 422 }));
    const user = userEvent.setup();
    renderAppAs('accountant', '/exits');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    await user.click((await screen.findAllByRole('menuitem', { name: 'تعديل', hidden: true }))[0] as HTMLElement);
    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    expect(within(form).getByLabelText(/سعر الكيلو/)).toHaveValue('٤٫٥');
    await user.click(within(form).getByRole('button', { name: 'حفظ' }));
    expect(await within(form).findByText('السعر مطلوب')).toBeInTheDocument();
  });
});

describe('Exit row menu', () => {
  const items = [
    exit(1, { created_by: 3, review_status: 'awaiting' }), // clerk's own, never priced
    exit(2, { created_by: 3, review_status: 'awaiting_edited' }), // clerk's own, priced before
    exit(3, { created_by: 5, review_status: 'awaiting' }), // someone else's
  ];
  const menuFor = async (user: ReturnType<typeof userEvent.setup>, index: number) => {
    await user.click((await screen.findAllByRole('button', { name: 'خيارات' }))[index] as HTMLElement);
    return (await screen.findAllByRole('menuitem', { hidden: true })).map((m) => m.textContent);
  };

  it('clerk: edit own, delete only own never-priced, nothing on others', async () => {
    serve(items);
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits');
    expect(await screen.findAllByRole('button', { name: 'خيارات' })).toHaveLength(2);
    expect(await menuFor(user, 0)).toEqual(['تعديل', 'حذف']);
  });

  it('clerk: a priced-before Exit offers edit only', async () => {
    serve(items);
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits');
    expect(await menuFor(user, 1)).toEqual(['تعديل']);
  });

  it('accountant: edit only. admin: edit and delete', async () => {
    serve(items);
    const user = userEvent.setup();
    const { unmount } = renderAppAs('accountant', '/exits');
    expect(await menuFor(user, 0)).toEqual(['تعديل']);
    unmount();
    renderAppAs('admin', '/exits');
    expect(await menuFor(user, 0)).toEqual(['تعديل', 'حذف']);
  });

  it('a clerk deletes an own never-priced Exit after confirming', async () => {
    const writes = serve(items);
    record(writes, 'delete', '/api/exits/1', () => new HttpResponse(null, { status: 204 }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits');
    await menuFor(user, 0);
    await user.click(screen.getAllByRole('menuitem', { name: 'حذف', hidden: true })[0] as HTMLElement);
    const dialog = await screen.findByRole('dialog');
    await user.click(within(dialog).getByRole('button', { name: 'حذف' }));
    await waitFor(() => { expect(writes).toEqual([{ method: 'delete', path: '/api/exits/1', body: undefined }]); });
  });
});

describe('Exit form: add a Buyer, Seller or Potato type from inside', () => {
  const posts: { path: string; body: unknown }[] = [];
  function serveAdds() {
    posts.length = 0;
    serve();
    server.use(
      http.get('/api/buyers/name-check', ({ request }) => {
        const name = new URL(request.url).searchParams.get('name');
        return HttpResponse.json({ duplicate: name === 'شركة النور', matches: name === 'شركة النور' ? [{ id: 1, name, phone: null }] : [] });
      }),
      http.get('/api/sellers/name-check', () => HttpResponse.json({ duplicate: false, matches: [] })),
      http.post('/api/buyers', async ({ request }) => {
        const body = (await request.json()) as { name: string };
        posts.push({ path: '/api/buyers', body });
        return HttpResponse.json({ id: 7, name: body.name, phone: null, duplicate_name: false, same_name_ids: [] }, { status: 201 });
      }),
      http.post('/api/sellers', async ({ request }) => {
        const body = (await request.json()) as { name: string };
        posts.push({ path: '/api/sellers', body });
        return HttpResponse.json({ id: 8, name: body.name, phone: null, duplicate_name: false, same_name_ids: [] }, { status: 201 });
      }),
      http.post('/api/potato-types', async ({ request }) => {
        const body = (await request.json()) as { name: string };
        posts.push({ path: '/api/potato-types', body });
        if (body.name === 'سبونته') return HttpResponse.json({ detail: 'هذا النوع موجود بالفعل بنفس الاسم', code: 'duplicate_name' }, { status: 409 });
        return HttpResponse.json({ id: 9, name: body.name }, { status: 201 });
      }),
    );
  }
  async function openForm(role: 'clerk' | 'accountant') {
    const user = userEvent.setup();
    renderAppAs(role, '/exits');
    await user.click(await screen.findByRole('button', { name: 'إضافة خروج' }));
    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    return { user, form };
  }
  const addOption = (name: string) => screen.findByText(`إضافة "${name}" جديد`, { selector: '[role=option] *' });

  it('a clerk adds a new Buyer, Seller and Potato type, which stay selected, with no money on screen', async () => {
    serveAdds();
    const { user, form } = await openForm('clerk');
    await user.type(within(form).getByRole('combobox', { name: /المشتري/ }), 'سوق جديد');
    await user.click(await addOption('سوق جديد'));
    await within(form).findByDisplayValue('سوق جديد');
    await user.type(within(form).getByRole('combobox', { name: /البائع/ }), 'سعيد');
    await user.click(await addOption('سعيد'));
    await within(form).findByDisplayValue('سعيد');
    await user.type(within(form).getByRole('combobox', { name: /النوع/ }), 'كارا');
    await user.click(await addOption('كارا'));
    await within(form).findByDisplayValue('كارا');
    expect(posts).toEqual([
      { path: '/api/buyers', body: { name: 'سوق جديد' } },
      { path: '/api/sellers', body: { name: 'سعيد' } },
      { path: '/api/potato-types', body: { name: 'كارا' } },
    ]);
    expect(form.textContent).not.toMatch(MONEY);
  });

  it('a Buyer with an existing name keeps «إضافة», asks, and «لا» saves nothing', async () => {
    serveAdds();
    const { user, form } = await openForm('accountant');
    await user.type(within(form).getByRole('combobox', { name: /المشتري/ }), 'شركة النور');
    await user.click(await addOption('شركة النور'));
    expect(await screen.findByText('يوجد مشتري بنفس الاسم، هل تريد المتابعة؟')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'لا' }));
    expect(posts).toEqual([]);
  });

  it('«نعم» on the duplicate question adds the Buyer', async () => {
    serveAdds();
    const { user, form } = await openForm('accountant');
    await user.type(within(form).getByRole('combobox', { name: /المشتري/ }), 'شركة النور');
    await user.click(await addOption('شركة النور'));
    await user.click(await screen.findByRole('button', { name: 'نعم' }));
    await waitFor(() => { expect(posts).toEqual([{ path: '/api/buyers', body: { name: 'شركة النور' } }]); });
  });

  it('a Potato type already in the list has no add option, and a near-duplicate shows the server refusal', async () => {
    serveAdds();
    const { user, form } = await openForm('clerk');
    const combo = within(form).getByRole('combobox', { name: /النوع/ });
    await user.type(combo, 'سبونتا');
    expect(screen.queryByText(/إضافة/, { selector: '[role=option] *' })).not.toBeInTheDocument();
    await user.clear(combo);
    await user.type(combo, 'سبونته');
    await user.click(await addOption('سبونته'));
    expect(await within(form).findByText('هذا النوع موجود بالفعل بنفس الاسم')).toBeInTheDocument();
  });
});
