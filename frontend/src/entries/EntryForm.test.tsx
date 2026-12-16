import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { beforeEach, describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';

const sellers = [{ id: 1, name: 'أحمد علي', phone: null }, { id: 2, name: 'محمود سالم', phone: null }];
const types = [{ id: 1, name: 'سبونتا' }, { id: 2, name: 'كارا' }];
const entry = (id: number, extra = {}) => ({
  id, seller_id: 1, potato_type_id: 1, weight: 12500.5, sacks_count: 250, truck_number: 'ن ع 9', chamber_number: 3,
  date: '2026-03-07', notes: 'ملاحظة', uuid: `u${id}`, version: 1, created_by: 3, updated_at: '2026-03-07T10:00:00', source: 'server', warnings: [], ...extra,
});
const localToday = () => { const d = new Date(); return `${String(d.getFullYear())}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };

/** Serves the lists; records every write as {method, path, body}. */
function serve(items: object[] = [entry(1)]) {
  const writes: { method: string; path: string; body: unknown }[] = [];
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: sellers, total: 2, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: types, total: 2, page: 1, page_size: 200 })),
    http.get('/api/entries', () => HttpResponse.json({ items, total: items.length, page: 1, page_size: 50 })),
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
// jsdom has no layout, so the menu's anchor counts as hidden and the dropdown gets display:none: ask for hidden items.
async function pick(user: ReturnType<typeof userEvent.setup>, label: string, option: string) {
  await user.click(screen.getByRole('combobox', { name: new RegExp(label) }));
  await user.click(await screen.findByText(option, { selector: '[role=option] *' }));
}

beforeEach(() => { localStorage.clear(); });

describe('Add an Entry', () => {
  it('a clerk records two Entries in a row: the form stays open, says «تم الحفظ», and prefills date, chamber and type', async () => {
    const writes = serve();
    record(writes, 'post', '/api/entries', (b) => HttpResponse.json(entry(9, b as object), { status: 201 }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries');
    await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
    await screen.findByRole('dialog', {}, { timeout: 8000 });

    const form = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await pick(user, 'البائع', 'أحمد علي');
    await pick(user, 'النوع', 'سبونتا');
    await user.type(within(form).getByLabelText(/العنبر/), '٣');
    await user.type(within(form).getByLabelText(/الوزن/), '٢٥٠٫٥');
    await user.type(within(form).getByLabelText(/الأكياس/), '120');
    await user.click(within(form).getByRole('button', { name: 'حفظ' }));

    expect(await screen.findByText('تم الحفظ')).toBeInTheDocument();
    expect(writes).toEqual([{
      method: 'post', path: '/api/entries',
      body: { seller_id: 1, potato_type_id: 1, chamber_number: 3, weight: 250.5, sacks_count: 120, truck_number: null, date: localToday(), notes: null },
    }]);
    // Still open and empty, but chamber and type are what the clerk used last.
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(within(form).getByLabelText(/الوزن/)).toHaveValue('');
    expect(within(form).getByLabelText(/العنبر/)).toHaveValue('٣');
    expect(screen.getByRole('combobox', { name: /النوع/ })).toHaveValue('سبونتا');
    expect(screen.getByRole('combobox', { name: /البائع/ })).toHaveValue('');

    await pick(user, 'البائع', 'محمود سالم');
    await user.type(within(form).getByLabelText(/الوزن/), '10');
    await user.type(within(form).getByLabelText(/الأكياس/), '2');
    await user.click(within(form).getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(writes).toHaveLength(2); });
    expect(writes[1]?.body).toMatchObject({ seller_id: 2, potato_type_id: 1, chamber_number: 3, weight: 10 });
  });

  it('remembers the last chamber and type on this device for the next visit', async () => {
    const writes = serve();
    record(writes, 'post', '/api/entries', (b) => HttpResponse.json(entry(9, b as object), { status: 201 }));
    const user = userEvent.setup();
    const first = renderAppAs('clerk', '/entries');
    await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
    await screen.findByRole('dialog', {}, { timeout: 8000 });
    await pick(user, 'البائع', 'أحمد علي');
    await pick(user, 'النوع', 'كارا');
    await user.type(screen.getByLabelText(/العنبر/), '7');
    await user.type(screen.getByLabelText(/الوزن/), '5');
    await user.type(screen.getByLabelText(/الأكياس/), '1');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));
    await screen.findByText('تم الحفظ');
    first.unmount();

    renderAppAs('clerk', '/entries');
    await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
    await screen.findByRole('dialog', {}, { timeout: 8000 });
    expect(screen.getByLabelText(/العنبر/)).toHaveValue('٧');
    expect(await screen.findByRole('combobox', { name: /النوع/ })).toHaveValue('كارا');
  });
});

async function openAddAndFill(user: ReturnType<typeof userEvent.setup>, role: 'clerk' | 'admin' | 'accountant' = 'clerk') {
  renderAppAs(role, '/entries');
  await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
  await screen.findByRole('dialog', {}, { timeout: 8000 });
  await pick(user, 'البائع', 'أحمد علي');
  await pick(user, 'النوع', 'سبونتا');
  await user.type(screen.getByLabelText(/العنبر/), '3');
  await user.type(screen.getByLabelText(/الوزن/), '100');
  await user.type(screen.getByLabelText(/الأكياس/), '10');
}

describe('Entry form validation', () => {
  it('shows an Arabic error under each field and sends nothing when weight, sacks or chamber are not above zero', async () => {
    const writes = serve();
    record(writes, 'post', '/api/entries', () => HttpResponse.json({}, { status: 201 }));
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries');
    await user.click(await screen.findByRole('button', { name: 'إضافة دخول' }));
    await screen.findByRole('dialog', {}, { timeout: 8000 });
    await user.type(screen.getByLabelText(/العنبر/), '٠');
    await user.type(screen.getByLabelText(/الوزن/), '-5');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    expect(await screen.findByText('اختر البائع')).toBeInTheDocument();
    expect(screen.getByText('رقم العنبر يجب أن يكون أكبر من صفر')).toBeInTheDocument();
    expect(screen.getByText('الوزن يجب أن يكون أكبر من صفر')).toBeInTheDocument();
    expect(screen.getByText('عدد الشكاير يجب أن يكون أكبر من صفر')).toBeInTheDocument();
    expect(writes).toHaveLength(0);
  });

  it('puts the server\'s 422 message under the field it names', async () => {
    const writes = serve();
    record(writes, 'post', '/api/entries', () => HttpResponse.json({ detail: 'الوزن يجب أن يكون أكبر من صفر', code: 'validation_error', fields: ['weight'] }, { status: 422 }));
    const user = userEvent.setup();
    await openAddAndFill(user);
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    const weight = screen.getByLabelText(/الوزن/);
    await waitFor(() => { expect(weight).toHaveAccessibleDescription('الوزن يجب أن يكون أكبر من صفر'); });
    expect(screen.queryByText('تم الحفظ')).not.toBeInTheDocument();
  });

  it('accepts Arabic-Indic and Western digits, with a decimal mark of either kind', async () => {
    const writes = serve();
    record(writes, 'post', '/api/entries', (b) => HttpResponse.json(entry(9, b as object), { status: 201 }));
    const user = userEvent.setup();
    await openAddAndFill(user);
    await user.clear(screen.getByLabelText(/الوزن/));
    await user.type(screen.getByLabelText(/الوزن/), '١٢٫٥');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(writes).toHaveLength(1); });
    expect(writes[0]?.body).toMatchObject({ weight: 12.5, sacks_count: 10, chamber_number: 3 });
  });
});

describe('Saving safely', () => {
  it('a double tap on «حفظ» sends one request and the button is disabled while it is saving', async () => {
    const writes = serve();
    let release: () => void = () => {};
    const gate = new Promise<void>((r) => { release = r; });
    server.use(http.post('/api/entries', async ({ request }) => {
      writes.push({ method: 'post', path: '/api/entries', body: await request.json() });
      await gate;
      return HttpResponse.json(entry(9), { status: 201 });
    }));
    const user = userEvent.setup();
    await openAddAndFill(user);
    const save = screen.getByRole('button', { name: 'حفظ' });
    await user.dblClick(save);
    await waitFor(() => { expect(save).toBeDisabled(); });
    release();
    await screen.findByText('تم الحفظ');
    expect(writes).toHaveLength(1);
  });

  it('keeps the form filled and warns, with a link to the list, when the network fails; it never retries', async () => {
    serve();
    let calls = 0;
    server.use(http.post('/api/entries', () => { calls += 1; return HttpResponse.error(); }));
    const user = userEvent.setup();
    await openAddAndFill(user);
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('تعذّر الاتصال. تأكد من القائمة أن العملية لم تُحفظ قبل إعادة المحاولة');
    expect(within(alert).getByRole('link', { name: 'الذهاب إلى القائمة' })).toHaveAttribute('href', '/entries');
    expect(screen.getByLabelText(/الوزن/)).toHaveValue('100');
    expect(calls).toBe(1);
    expect(screen.getByRole('button', { name: 'حفظ' })).toBeEnabled();
  });
});

describe('Edit and delete', () => {
  it('shows ⋮ only on a clerk\'s own Entries, with edit and delete', async () => {
    serve([entry(1, { created_by: 3 }), entry(2, { created_by: 1 })]);
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries');
    const cards = await screen.findAllByRole('listitem');
    expect(within(cards[1] as HTMLElement).queryByRole('button', { name: 'خيارات' })).not.toBeInTheDocument();
    await user.click(within(cards[0] as HTMLElement).getByRole('button', { name: 'خيارات' }));
    expect(await screen.findByRole('menuitem', { name: 'تعديل', hidden: true })).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: 'حذف', hidden: true })).toBeInTheDocument();
  });

  it('gives an Accountant edit on every Entry and no delete; an Admin gets both', async () => {
    serve([entry(1, { created_by: 1 })]);
    const user = userEvent.setup();
    const first = renderAppAs('accountant', '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    expect(await screen.findByRole('menuitem', { name: 'تعديل', hidden: true })).toBeInTheDocument();
    expect(screen.queryByRole('menuitem', { name: 'حذف', hidden: true })).not.toBeInTheDocument();
    first.unmount();

    renderAppAs('admin', '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    expect(await screen.findByRole('menuitem', { name: 'حذف', hidden: true })).toBeInTheDocument();
  });

  it('asks before deleting, with the cancel button focused, and deletes on confirm', async () => {
    const writes = serve();
    record(writes, 'delete', '/api/entries/1', () => new HttpResponse(null, { status: 204 }));
    const user = userEvent.setup();
    renderAppAs('admin', '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    await user.click(await screen.findByRole('menuitem', { name: 'حذف', hidden: true }));

    const dialog = await screen.findByRole('dialog', {}, { timeout: 8000 });
    await waitFor(() => { expect(within(dialog).getByRole('button', { name: 'إلغاء' })).toHaveFocus(); });
    expect(writes).toHaveLength(0);
    await user.click(within(dialog).getByRole('button', { name: 'حذف' }));
    await waitFor(() => { expect(writes).toEqual([{ method: 'delete', path: '/api/entries/1', body: undefined }]); });
    await waitFor(() => { expect(screen.queryByRole('dialog')).not.toBeInTheDocument(); });
  });

  it('sends the version when editing, and closes when saved', async () => {
    const writes = serve([entry(1, { version: 4 })]);
    record(writes, 'put', '/api/entries/1', (b) => HttpResponse.json(entry(1, b as object)));
    const user = userEvent.setup();
    renderAppAs('admin', '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    await user.click(await screen.findByRole('menuitem', { name: 'تعديل', hidden: true }));
    const weight = await screen.findByLabelText(/الوزن/);
    expect(weight).toHaveValue('١٢٥٠٠٫٥');
    await user.clear(weight);
    await user.type(weight, '99');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    await waitFor(() => { expect(writes).toHaveLength(1); });
    expect(writes[0]?.body).toMatchObject({ weight: 99, version: 4, seller_id: 1, potato_type_id: 1, chamber_number: 3, truck_number: 'ن ع 9', notes: 'ملاحظة', date: '2026-03-07' });
    await waitFor(() => { expect(screen.queryByRole('dialog')).not.toBeInTheDocument(); });
  });

  it('on a stale edit keeps the form open with the server\'s message, and «إعادة التحميل» loads the current record into it', async () => {
    const writes = serve([entry(1, { version: 1 })]);
    record(writes, 'put', '/api/entries/1', () => HttpResponse.json({ detail: 'هذا السجل تم تعديله من مستخدم آخر، أعد التحميل', code: 'stale_version' }, { status: 409 }));
    server.use(http.get('/api/entries/1', () => HttpResponse.json(entry(1, { version: 2, weight: 777, notes: 'غيّره غيري' }))));
    const user = userEvent.setup();
    renderAppAs('admin', '/entries');
    await user.click(await screen.findByRole('button', { name: 'خيارات' }));
    await user.click(await screen.findByRole('menuitem', { name: 'تعديل', hidden: true }));
    await user.type(await screen.findByLabelText(/ملاحظات/), ' زيادة');
    await user.click(screen.getByRole('button', { name: 'حفظ' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('هذا السجل تم تعديله من مستخدم آخر، أعد التحميل');
    expect(writes).toHaveLength(1); // not retried, not merged
    await user.click(within(alert).getByRole('button', { name: 'إعادة التحميل' }));

    await waitFor(() => { expect(screen.getByLabelText(/الوزن/)).toHaveValue('٧٧٧'); });
    expect(screen.getByLabelText(/ملاحظات/)).toHaveValue('غيّره غيري');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    record(writes, 'put', '/api/entries/1', (b) => HttpResponse.json(entry(1, b as object)));
    await user.click(screen.getByRole('button', { name: 'حفظ' }));
    await waitFor(() => { expect(writes).toHaveLength(2); });
    expect(writes[1]?.body).toMatchObject({ version: 2 });
  });
});
