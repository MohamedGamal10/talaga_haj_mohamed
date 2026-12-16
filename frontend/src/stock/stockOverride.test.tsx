import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import type { Role } from '../auth/AuthProvider';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';

const MESSAGE = 'الكمية المطلوبة أكبر من المخزون المتاح';
const ENTRY_MESSAGE = 'لا يمكن إتمام هذا التغيير لأن الكميات المباعة من هذا المكان ستصبح أكبر من المخزون';
const named = (list: string[]) => list.map((name, i) => ({ id: i + 1, name, phone: null }));
const exit = (id: number, extra = {}) => ({
  id, version: 1, buyer_id: 1, buyer_name: 'شركة النور', seller_id: 1, seller_name: 'أحمد علي', potato_type_id: 1,
  potato_type_name: 'سبونتا', weight: 100, sacks_count: 10, chamber_number: 3, date: '2026-03-07', notes: null,
  review_status: 'awaiting', created_by: 3, ...extra,
});
const entry = (id: number, extra = {}) => ({
  id, seller_id: 1, potato_type_id: 1, weight: 500, sacks_count: 50, truck_number: null, chamber_number: 3,
  date: '2026-03-07', notes: null, uuid: `u${id}`, version: 1, created_by: 3, updated_at: '2026-03-07T10:00:00', source: 'server', warnings: [], ...extra,
});
const refusal = (figures: boolean, message = MESSAGE) =>
  HttpResponse.json({ detail: message, code: 'insufficient_stock', ...(figures ? { available_weight: 80, available_sacks: 8 } : {}) }, { status: 409 });

type Write = { method: string; url: string; body: unknown };
function serve() {
  const writes: Write[] = [];
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: named(['أحمد علي']), total: 1, page: 1, page_size: 200 })),
    http.get('/api/buyers', () => HttpResponse.json({ items: named(['شركة النور']), total: 1, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: [{ id: 1, name: 'سبونتا' }], total: 1, page: 1, page_size: 200 })),
    http.get('/api/exits', () => HttpResponse.json({ items: [exit(1, { review_status: 'none', price_per_unit: '4.50', total_price: '450.00' })], total: 1, page: 1, page_size: 50 })),
    http.get('/api/entries', () => HttpResponse.json({ items: [entry(1)], total: 1, page: 1, page_size: 50 })),
    http.get('/api/review-queue/count', () => HttpResponse.json({ count: 0 })),
  );
  return writes;
}
/** `answers` is used in order for the requests to `path`; the last one repeats. */
function answer(writes: Write[], method: 'post' | 'put' | 'delete', path: string, ...answers: (() => Response)[]) {
  let n = 0;
  server.use(http[method](path, async ({ request }) => {
    const body = method === 'delete' ? undefined : await request.json();
    writes.push({ method, url: request.url, body });
    const respond = answers[Math.min(n, answers.length - 1)] as () => Response;
    n += 1;
    return respond();
  }));
}
async function pick(user: ReturnType<typeof userEvent.setup>, label: string, option: string) {
  await user.click(screen.getByRole('combobox', { name: new RegExp(label) }));
  await user.click(await screen.findByText(option, { selector: '[role=option] *' }));
}
async function fillExit(user: ReturnType<typeof userEvent.setup>, form: HTMLElement, priced: boolean) {
  await pick(user, 'المشتري', 'شركة النور');
  await pick(user, 'البائع', 'أحمد علي');
  await pick(user, 'النوع', 'سبونتا');
  await user.type(within(form).getByLabelText(/العنبر/), '٣');
  await user.type(within(form).getByLabelText(/الوزن/), '١٠٠');
  await user.type(within(form).getByLabelText(/الأكياس/), '10');
  if (priced) await user.type(within(form).getByLabelText(/سعر الكيلو/), '٤٫٥');
}
async function openExitForm(role: Role, priced: boolean) {
  const user = userEvent.setup();
  renderAppAs(role, '/exits');
  await user.click(await screen.findByRole('button', { name: 'إضافة خروج' }));
  const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
  await fillExit(user, form, priced);
  return { user, form };
}
const save = (user: ReturnType<typeof userEvent.setup>, form: HTMLElement) => user.click(within(form).getByRole('button', { name: 'حفظ' }));

beforeEach(() => { localStorage.clear(); });

describe('an Exit over Stock', () => {
  it('Data entry clerk: only the server message, no figure anywhere', async () => {
    const writes = serve();
    answer(writes, 'post', '/api/exits', () => refusal(false));
    const { user, form } = await openExitForm('clerk', false);
    await save(user, form);
    expect(await within(form).findByText(MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText('حفظ مع تجاوز المخزون')).not.toBeInTheDocument();
    // the server sent no figures; the screen (the form, not the page's style tags) has no available figure
    expect(form.textContent).not.toMatch(/المتاح:|٨٠|٨ أكياس/);
    expect(form.textContent).not.toMatch(/كجم و/);
    expect(writes).toHaveLength(1);
  });

  it('Accountant: the available figures under the weight field, no override', async () => {
    const writes = serve();
    answer(writes, 'post', '/api/exits', () => refusal(true));
    const { user, form } = await openExitForm('accountant', true);
    await save(user, form);
    expect(await within(form).findByText(`${MESSAGE}. المتاح: ٨٠ كجم و ٨ أكياس`)).toBeInTheDocument();
    expect(screen.queryByText('حفظ مع تجاوز المخزون')).not.toBeInTheDocument();
    expect(writes).toHaveLength(1);
  });

  it('Admin: the violet dialog with the figures; cancel keeps the form and sends nothing more', async () => {
    const writes = serve();
    answer(writes, 'post', '/api/exits', () => refusal(true));
    const { user, form } = await openExitForm('admin', true);
    await save(user, form);
    const dialog = await screen.findByRole('dialog', { name: 'تجاوز المخزون' });
    expect(within(dialog).getByText('الوزن المتاح').nextSibling).toHaveTextContent('٨٠ كجم');
    expect(within(dialog).getByText('الأكياس المتاحة').nextSibling).toHaveTextContent('٨');
    expect(within(dialog).getByText('الوزن المراد حفظه').nextSibling).toHaveTextContent('١٠٠ كجم');
    expect(within(dialog).getByRole('button', { name: 'إلغاء' })).toHaveFocus();
    await user.click(within(dialog).getByRole('button', { name: 'إلغاء' }));
    await waitFor(() => { expect(screen.queryByRole('dialog', { name: 'تجاوز المخزون' })).not.toBeInTheDocument(); });
    expect(within(form).getByLabelText(/الوزن/)).toHaveValue('١٠٠');
    expect(writes).toHaveLength(1);
  });

  it('Admin: «حفظ مع تجاوز المخزون» sends the same Exit again with override_stock: true and ends in «تم الحفظ»', async () => {
    const writes = serve();
    answer(writes, 'post', '/api/exits', () => refusal(true), () => HttpResponse.json({ ...exit(9), review_status: 'none', warnings: [] }, { status: 201 }));
    const { user, form } = await openExitForm('admin', true);
    await save(user, form);
    const dialog = await screen.findByRole('dialog', { name: 'تجاوز المخزون' });
    await user.click(within(dialog).getByRole('button', { name: 'حفظ مع تجاوز المخزون' }));
    expect(await screen.findByText('تم الحفظ')).toBeInTheDocument();
    expect(writes).toHaveLength(2);
    expect(writes[0]?.body).not.toHaveProperty('override_stock');
    expect(writes[1]?.body).toMatchObject({ weight: 100, sacks_count: 10, price_per_unit: 4.5, override_stock: true });
    expect(screen.queryByRole('dialog', { name: 'تجاوز المخزون' })).not.toBeInTheDocument();
  });

  it('shows the sacks warning as a yellow notice after a successful save', async () => {
    const writes = serve();
    answer(writes, 'post', '/api/exits', () => HttpResponse.json({ ...exit(9), warnings: ['عدد الأكياس أكبر من المخزون'] }, { status: 201 }));
    const { user, form } = await openExitForm('clerk', false);
    await save(user, form);
    expect(await screen.findByText('تم الحفظ')).toBeInTheDocument();
    expect(within(form).getByText('عدد الأكياس أكبر من المخزون')).toBeInTheDocument();
    await user.type(within(form).getByLabelText(/الوزن/), '1');
    expect(within(form).queryByText('عدد الأكياس أكبر من المخزون')).not.toBeInTheDocument();
  });
});

describe('an Entry edit or delete that would leave Stock below zero', () => {
  async function editFirst(role: Role) {
    const user = userEvent.setup();
    renderAppAs(role, '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    await user.click(await screen.findByRole('menuitem', { name: 'تعديل', hidden: true }));
    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await user.clear(within(form).getByLabelText(/الوزن/));
    await user.type(within(form).getByLabelText(/الوزن/), '١٠٠');
    return { user, form };
  }

  it('Admin edit: the override dialog, then the edit is re-sent with override_stock', async () => {
    const writes = serve();
    answer(writes, 'put', '/api/entries/1', () => refusal(true, ENTRY_MESSAGE), () => HttpResponse.json(entry(1, { weight: 100 })));
    const { user, form } = await editFirst('admin');
    await save(user, form);
    const dialog = await screen.findByRole('dialog', { name: 'تجاوز المخزون' });
    expect(within(dialog).getByText(ENTRY_MESSAGE)).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'حفظ مع تجاوز المخزون' }));
    await waitFor(() => { expect(writes).toHaveLength(2); });
    expect(writes[1]?.body).toMatchObject({ weight: 100, override_stock: true, version: 1 });
    await waitFor(() => { expect(screen.queryByRole('dialog')).not.toBeInTheDocument(); });
  });

  it('Accountant edit: the figures under the weight field', async () => {
    const writes = serve();
    answer(writes, 'put', '/api/entries/1', () => refusal(true, ENTRY_MESSAGE));
    const { user, form } = await editFirst('accountant');
    await save(user, form);
    expect(await within(form).findByText(`${ENTRY_MESSAGE}. المتاح: ٨٠ كجم و ٨ أكياس`)).toBeInTheDocument();
    expect(screen.queryByText('حفظ مع تجاوز المخزون')).not.toBeInTheDocument();
  });

  it('Clerk edit: only the server message', async () => {
    const writes = serve();
    answer(writes, 'put', '/api/entries/1', () => refusal(false, ENTRY_MESSAGE));
    const { user, form } = await editFirst('clerk');
    await save(user, form);
    expect(await within(form).findByText(ENTRY_MESSAGE)).toBeInTheDocument();
    expect(form.textContent).not.toMatch(/المتاح:/);
  });

  it('Admin delete: the override dialog, then DELETE again with override_stock=true', async () => {
    const writes = serve();
    answer(writes, 'delete', '/api/entries/1', () => refusal(true, ENTRY_MESSAGE), () => new HttpResponse(null, { status: 204 }));
    const user = userEvent.setup();
    renderAppAs('admin', '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    await user.click(await screen.findByRole('menuitem', { name: 'حذف', hidden: true }));
    await user.click(within(await screen.findByRole('dialog', { name: 'حذف دخول' })).getByRole('button', { name: 'حذف' }));
    const dialog = await screen.findByRole('dialog', { name: 'تجاوز المخزون' });
    expect(within(dialog).getByText('الوزن المراد حذفه').nextSibling).toHaveTextContent('٥٠٠ كجم');
    await user.click(within(dialog).getByRole('button', { name: 'حفظ مع تجاوز المخزون' }));
    await waitFor(() => { expect(writes).toHaveLength(2); });
    expect(new URL(writes[0]?.url ?? '').search).toBe('');
    expect(new URL(writes[1]?.url ?? '').searchParams.get('override_stock')).toBe('true');
  });
});
