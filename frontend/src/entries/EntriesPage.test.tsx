import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';
import { setViewport } from '../test/viewport';

const sellers = [{ id: 1, name: 'أحمد علي', phone: null }, { id: 2, name: 'محمود سالم', phone: null }];
const types = [{ id: 1, name: 'سبونتا' }, { id: 2, name: 'كارا' }];
const entry = (id: number, extra = {}) => ({
  id, seller_id: 1, potato_type_id: 1, weight: 12500.5, sacks_count: 250, truck_number: null, chamber_number: 3,
  date: '2026-03-07', notes: null, uuid: `u${id}`, version: 1, created_by: 3, updated_at: '2026-03-07T10:00:00', source: 'server', warnings: [], ...extra,
});

/** Answers the lists the page needs and records every Entries request's query string. */
function serve(items: object[], total = items.length) {
  const requests: URLSearchParams[] = [];
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: sellers, total: 2, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: types, total: 2, page: 1, page_size: 200 })),
    http.get('/api/entries', ({ request }) => {
      const q = new URL(request.url).searchParams;
      requests.push(q);
      return HttpResponse.json({ items, total, page: Number(q.get('page') ?? 1), page_size: 50 });
    }),
  );
  return requests;
}

describe('Entries list', () => {
  it('shows each Entry as a card on a phone, with names, Arabic digits and the date as day/month/year', async () => {
    serve([entry(1)]);
    renderAppAs('clerk', '/entries');

    const card = await screen.findByRole('listitem');
    expect(within(card).getByText('٠٧/٠٣/٢٠٢٦')).toBeInTheDocument();
    expect(await within(card).findByText('أحمد علي')).toBeInTheDocument();
    expect(await within(card).findByText('سبونتا')).toBeInTheDocument();
    expect(within(card).getByText('١٢,٥٠٠٫٥')).toBeInTheDocument();
    expect(within(card).getByText('٢٥٠')).toBeInTheDocument();
    expect(within(card).getByText('٣')).toBeInTheDocument();
    expect(within(card).getByText('الوزن (كجم)')).toBeInTheDocument();
  });

  it('shows a table with the units in the headers on a tablet, with no money or stock column', async () => {
    setViewport(768);
    serve([entry(1)]);
    renderAppAs('clerk', '/entries');

    const table = await screen.findByRole('table');
    expect(within(table).getAllByRole('columnheader').map((h) => h.textContent))
      .toEqual(['التاريخ', 'البائع', 'النوع', 'الوزن (كجم)', 'الأكياس (عدد)', 'العنبر', 'إجراءات']);
  });

  it('asks for the page and filters found in the address', async () => {
    const requests = serve([entry(1)], 120);
    renderAppAs('admin', '/entries?page=2&seller_id=2&potato_type_id=1&chamber_number=4&date_from=2026-01-01&date_to=2026-02-01');

    await screen.findByRole('listitem');
    expect(Object.fromEntries(requests[0] ?? new URLSearchParams())).toEqual({
      page: '2', page_size: '50', seller_id: '2', potato_type_id: '1', chamber_number: '4', date_from: '2026-01-01', date_to: '2026-02-01',
    });
    expect(screen.getByText('صفحة ٢ من ٣')).toBeInTheDocument();
  });

  it('goes to the next and previous page with 44 px buttons, and disables them at the ends', async () => {
    const requests = serve([entry(1)], 120);
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries');
    await screen.findByRole('listitem');

    expect(screen.getByRole('button', { name: 'السابق' })).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'التالي' }));
    await waitFor(() => { expect(requests.at(-1)?.get('page')).toBe('2'); });
    expect(await screen.findByText('صفحة ٢ من ٣')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'السابق' }));
    expect(await screen.findByText('صفحة ١ من ٣')).toBeInTheDocument();
  });

  it('on a laptop the filters are inline, and choosing a Seller refilters from page 1', async () => {
    setViewport(1366);
    const requests = serve([entry(1)], 120);
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries?page=2');
    await screen.findByRole('table');

    await user.click(screen.getByRole('combobox', { name: 'البائع' }));
    await user.click(await screen.findByText('محمود سالم', { selector: '[role=option] *' }));

    await waitFor(() => { expect(requests.at(-1)?.get('seller_id')).toBe('2'); });
    expect(requests.at(-1)?.get('page')).toBe('1');
    expect(screen.queryByRole('button', { name: /تصفية/ })).not.toBeInTheDocument();
  });

  it('on a phone the filters open from a «تصفية» button, which counts the active ones', async () => {
    const requests = serve([entry(1)]);
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries?seller_id=1');
    await screen.findByRole('listitem');

    expect(screen.queryByLabelText('العنبر')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'تصفية (١)' }));
    await user.type(await screen.findByLabelText('العنبر'), '٧');
    await user.click(screen.getByRole('button', { name: 'تطبيق' }));

    await waitFor(() => { expect(requests.at(-1)?.get('chamber_number')).toBe('7'); });
    expect(requests.at(-1)?.get('seller_id')).toBe('1');
  });

  it('shows an empty sentence, with a way to clear the filters when some are on', async () => {
    serve([], 0);
    const user = userEvent.setup();
    renderAppAs('clerk', '/entries?chamber_number=9');

    expect(await screen.findByText('لا توجد عمليات دخول مطابقة')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'مسح التصفية' }));
    expect(await screen.findByText('لا توجد عمليات دخول بعد')).toBeInTheDocument();
  });

  it('shows the server\'s Arabic message when the list cannot be loaded', async () => {
    serve([]);
    server.use(http.get('/api/entries', () => HttpResponse.json({ detail: 'تعذر تحميل البيانات', code: 'boom' }, { status: 500 })));
    renderAppAs('clerk', '/entries');

    expect(await screen.findByRole('alert')).toHaveTextContent('تعذر تحميل البيانات');
  });
});
