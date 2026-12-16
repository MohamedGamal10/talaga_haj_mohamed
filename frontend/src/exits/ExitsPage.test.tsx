import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';
import { setViewport } from '../test/viewport';

const named = (list: string[]) => list.map((name, i) => ({ id: i + 1, name, phone: null }));
const base = (id: number, extra = {}) => ({
  id, version: 1, buyer_id: 1, buyer_name: 'شركة النور', seller_id: 1, seller_name: 'أحمد علي', potato_type_id: 1,
  potato_type_name: 'سبونتا', weight: 12500.5, sacks_count: 250, chamber_number: 3, date: '2026-03-07', notes: null,
  review_status: 'none', ...extra,
});
/** What the API sends a clerk: no price keys at all. */
const clerkRow = base;
/** What it sends staff. */
const staffRow = (id: number, extra = {}) => base(id, { price_per_unit: '4.50', total_price: '56252.25', ...extra });

function serve(items: object[], total = items.length) {
  const requests: URLSearchParams[] = [];
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: named(['أحمد علي', 'محمود سالم']), total: 2, page: 1, page_size: 200 })),
    http.get('/api/buyers', () => HttpResponse.json({ items: named(['شركة النور', 'مخازن الدلتا']), total: 2, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: [{ id: 1, name: 'سبونتا' }], total: 1, page: 1, page_size: 200 })),
    http.get('/api/exits', ({ request }) => {
      const q = new URL(request.url).searchParams;
      requests.push(q);
      return HttpResponse.json({ items, total, page: Number(q.get('page') ?? 1), page_size: 50 });
    }),
  );
  return requests;
}

const MONEY = /سعر|إجمالي|المبلغ|مبيعات|المخزون|جنيه|ج\.م|٤٫٥|٥٦,٢٥٢/;

describe('Exits list', () => {
  it('shows a clerk each Exit as a card with buyer, seller, type, weight, sacks and chamber, and nothing about money', async () => {
    serve([clerkRow(1)]);
    renderAppAs('clerk', '/exits');

    const card = await screen.findByRole('listitem');
    expect(within(card).getByText('٠٧/٠٣/٢٠٢٦')).toBeInTheDocument();
    expect(await within(card).findByText('شركة النور')).toBeInTheDocument();
    expect(within(card).getByText('أحمد علي')).toBeInTheDocument();
    expect(within(card).getByText('سبونتا')).toBeInTheDocument();
    expect(within(card).getByText('١٢,٥٠٠٫٥')).toBeInTheDocument();
    expect(within(card).getByText('٢٥٠')).toBeInTheDocument();
    expect(card.textContent).not.toMatch(MONEY);
  });

  it('gives a clerk a table with no price, total or stock column and no empty column', async () => {
    setViewport(768);
    serve([clerkRow(1)]);
    renderAppAs('clerk', '/exits');

    const table = await screen.findByRole('table');
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent))
      .toEqual(['التاريخ', 'المشتري', 'البائع', 'النوع', 'الوزن (كجم)', 'الأكياس (عدد)', 'العنبر', 'إجراءات']);
    expect(document.body.textContent).not.toMatch(MONEY);
  });

  it.each(['accountant', 'admin'] as const)('shows %s the price per kg and the total, in Arabic digits with two decimals', async (role) => {
    setViewport(768);
    serve([staffRow(1)]);
    renderAppAs(role, '/exits');

    const table = await screen.findByRole('table');
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent))
      .toEqual(['التاريخ', 'المشتري', 'البائع', 'النوع', 'الوزن (كجم)', 'الأكياس (عدد)', 'العنبر', 'سعر الكيلو (جنيه)', 'الإجمالي (جنيه)', 'إجراءات']);
    expect(within(table).getByText('٤٫٥٠')).toBeInTheDocument();
    expect(within(table).getByText('٥٦,٢٥٢٫٢٥')).toBeInTheDocument();
  });

  it('shows a dash for the price of an Exit not priced yet', async () => {
    serve([staffRow(1, { price_per_unit: null, total_price: null, review_status: 'awaiting' })]);
    renderAppAs('accountant', '/exits');

    const card = await screen.findByRole('listitem');
    expect(within(card).getAllByText('—').length).toBeGreaterThanOrEqual(2);
  });

  it('marks an Exit awaiting review with a chip, and an edited one with its own chip, and a reviewed one with none', async () => {
    serve([staffRow(1, { review_status: 'awaiting' }), staffRow(2, { review_status: 'awaiting_edited' }), staffRow(3)]);
    renderAppAs('accountant', '/exits');

    const [first, second, third] = (await screen.findAllByRole('listitem')) as [HTMLElement, HTMLElement, HTMLElement];
    expect(within(first).getByText('بانتظار المراجعة')).toBeInTheDocument();
    expect(within(second).getByText('عُدّلت، بانتظار المراجعة')).toBeInTheDocument();
    expect(within(third).queryByText(/بانتظار المراجعة/)).not.toBeInTheDocument();
  });

  it('shows a clerk the chip of their own awaiting Exit, still without money', async () => {
    serve([clerkRow(1, { review_status: 'awaiting_edited' })]);
    renderAppAs('clerk', '/exits');

    const card = await screen.findByRole('listitem');
    expect(within(card).getByText('عُدّلت، بانتظار المراجعة')).toBeInTheDocument();
    expect(card.textContent).not.toMatch(MONEY);
  });

  it('filters by Buyer like the other filters, in the address, from page 1', async () => {
    setViewport(1366);
    const requests = serve([clerkRow(1)], 120);
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits?page=2&buyer_id=1&seller_id=2');
    await screen.findByRole('table');

    expect(Object.fromEntries(requests[0] ?? new URLSearchParams())).toMatchObject({ page: '2', buyer_id: '1', seller_id: '2', page_size: '50' });
    await user.click(screen.getByRole('combobox', { name: 'المشتري' }));
    await user.click(await screen.findByText('مخازن الدلتا', { selector: '[role=option] *' }));
    await waitFor(() => { expect(requests.at(-1)?.get('buyer_id')).toBe('2'); });
    expect(requests.at(-1)?.get('page')).toBe('1');
  });

  it('pages like Entries', async () => {
    serve([clerkRow(1)], 120);
    const user = userEvent.setup();
    renderAppAs('clerk', '/exits');
    await screen.findByRole('listitem');
    await user.click(screen.getByRole('button', { name: 'التالي' }));
    expect(await screen.findByText('صفحة ٢ من ٣')).toBeInTheDocument();
  });

  it('has its own empty sentences, and shows the server message on failure', async () => {
    serve([], 0);
    renderAppAs('clerk', '/exits');
    expect(await screen.findByText('لا توجد عمليات خروج بعد')).toBeInTheDocument();
  });

  it('shows the Arabic server message when the list cannot load', async () => {
    serve([]);
    server.use(http.get('/api/exits', () => HttpResponse.json({ detail: 'تعذر تحميل البيانات', code: 'boom' }, { status: 500 })));
    renderAppAs('clerk', '/exits');
    expect(await screen.findByRole('alert')).toHaveTextContent('تعذر تحميل البيانات');
  });
});
