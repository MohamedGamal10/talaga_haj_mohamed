import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { renderAppAs } from '../test/render';
import { server } from '../test/server';
import { setViewport } from '../test/viewport';

const named = (list: string[]) => list.map((name, i) => ({ id: i + 1, name, phone: null }));
const row = (id: number, extra = {}) => ({
  id, version: 4, buyer_id: 1, buyer_name: 'شركة النور', seller_id: 1, seller_name: 'أحمد علي', potato_type_id: 1,
  potato_type_name: 'سبونتا', weight: 200, sacks_count: 10, chamber_number: 3, date: '2026-03-07', notes: null,
  review_status: 'awaiting', price_per_unit: null, total_price: null, ...extra,
});

/** A queue that shrinks as Exits are priced or confirmed, and a count that follows it. */
function serve(initial: object[]) {
  let items = initial;
  const writes: { path: string; body: Record<string, unknown> }[] = [];
  let counts = 0;
  server.use(
    http.get('/api/sellers', () => HttpResponse.json({ items: named(['أحمد علي', 'محمود سالم']), total: 2, page: 1, page_size: 200 })),
    http.get('/api/buyers', () => HttpResponse.json({ items: named(['شركة النور']), total: 1, page: 1, page_size: 200 })),
    http.get('/api/potato-types', () => HttpResponse.json({ items: [{ id: 1, name: 'سبونتا' }], total: 1, page: 1, page_size: 200 })),
    http.get('/api/exits', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 })),
    http.get('/api/review-queue', () => HttpResponse.json({ items, total: items.length, page: 1, page_size: 50 })),
    http.get('/api/review-queue/count', () => { counts += 1; return HttpResponse.json({ count: items.length }); }),
    http.post('/api/exits/:id/:action', async ({ request, params }) => {
      const body = (await request.json()) as Record<string, unknown>;
      writes.push({ path: `${String(params['id'])}/${String(params['action'])}`, body });
      items = items.filter((i) => (i as { id: number }).id !== Number(params['id']));
      return HttpResponse.json({});
    }),
  );
  return { writes, counts: () => counts };
}

describe('Review queue', () => {
  it('prices an awaiting Exit from its card with a live total; the card leaves and the badge goes down', async () => {
    const s = serve([row(1), row(2)]);
    const user = userEvent.setup();
    renderAppAs('accountant', '/review-queue');

    const cards = await screen.findAllByRole('listitem', { name: undefined }, { timeout: 4000 });
    const card = cards.find((c) => within(c).queryByText('تسعير'));
    if (!card) throw new Error('no card with an action');
    expect(within(card).getByText('شركة النور')).toBeInTheDocument();
    expect(within(card).getByText('بانتظار المراجعة')).toBeInTheDocument();
    expect(within(card).getByRole('button', { name: 'تسعير' })).toBeDisabled();

    await user.type(within(card).getByLabelText(/سعر الكيلو/), '٣٫٢٥');
    expect(within(card).getByText('الإجمالي: ٦٥٠٫٠٠ جنيه')).toBeInTheDocument();
    expect((await screen.findAllByTestId('review-badge'))[0]).toHaveTextContent('٢');

    await user.click(within(card).getByRole('button', { name: 'تسعير' }));
    expect(s.writes).toEqual([{ path: '1/price', body: { price_per_unit: 3.25, version: 4 } }]);
    expect(await screen.findByText('تم التسعير')).toBeInTheDocument();
    await waitFor(() => { expect(screen.getAllByRole('listitem').filter((c) => within(c).queryByText('تسعير'))).toHaveLength(1); });
    await waitFor(() => { expect(screen.getAllByTestId('review-badge')[0]).toHaveTextContent('١'); });
  });

  it('shows what an edited-again Exit changed (old → new), its current price, and confirms it', async () => {
    const s = serve([row(7, {
      review_status: 'awaiting_edited', price_per_unit: '4.50', total_price: '900.00',
      changes: { old: { weight: 100, seller_id: 1, price_per_unit: '4.50', review_status: 'none' }, new: { weight: 200, seller_id: 2, price_per_unit: '4.50', review_status: 'awaiting_edited' } },
    })]);
    const user = userEvent.setup();
    renderAppAs('admin', '/review-queue');

    const card = (await screen.findAllByRole('listitem'))[0];
    if (!card) throw new Error('no card');
    const changes = within(card).getByRole('list', { name: 'التعديلات' });
    expect(changes).toHaveTextContent('الوزن (كجم): ١٠٠ ← ٢٠٠');
    expect(changes).toHaveTextContent('البائع: أحمد علي ← محمود سالم');
    expect(changes).not.toHaveTextContent('سعر');
    expect(within(card).getByText('عُدّلت، بانتظار المراجعة')).toBeInTheDocument();
    expect(within(card).getByText(/السعر الحالي/)).toHaveTextContent('٤٫٥٠');
    expect(within(card).queryByLabelText(/سعر الكيلو/)).not.toBeInTheDocument();

    await user.click(within(card).getByRole('button', { name: 'تعديل السعر' }));
    expect(within(card).getByLabelText(/سعر الكيلو/)).toBeInTheDocument();
    await user.click(within(card).getByRole('button', { name: 'تأكيد' }));
    expect(s.writes).toEqual([{ path: '7/confirm', body: { version: 4 } }]);
    expect(await screen.findByText('تم التأكيد')).toBeInTheDocument();
    await waitFor(() => { expect(screen.queryByRole('list', { name: 'عمليات الخروج بانتظار المراجعة' })).not.toBeInTheDocument(); });
  });

  it('on 409 stale_version shows the reload and does not remove the card', async () => {
    serve([row(1)]);
    server.use(http.post('/api/exits/:id/price', () => HttpResponse.json({ detail: 'تم تعديل السجل', code: 'stale_version' }, { status: 409 })));
    const user = userEvent.setup();
    renderAppAs('accountant', '/review-queue');
    const card = await screen.findByRole('listitem');
    await user.type(within(card).getByLabelText(/سعر الكيلو/), '2');
    await user.click(within(card).getByRole('button', { name: 'تسعير' }));
    expect(await within(card).findByRole('button', { name: 'إعادة التحميل' })).toBeInTheDocument();
  });

  it('after a stale_version, «إعادة التحميل» refetches and puts the card back to its price form with the fresh version', async () => {
    let version = 4;
    const sent: unknown[] = [];
    serve([row(1)]);
    server.use(
      http.get('/api/review-queue', () => HttpResponse.json({ items: [row(1, { version })], total: 1, page: 1, page_size: 50 })),
      http.post('/api/exits/:id/price', async ({ request }) => {
        const body = (await request.json()) as { version: number };
        sent.push(body.version);
        if (body.version === 4) { version = 5; return HttpResponse.json({ detail: 'تم تعديل السجل', code: 'stale_version' }, { status: 409 }); }
        return HttpResponse.json({});
      }),
    );
    const user = userEvent.setup();
    renderAppAs('accountant', '/review-queue');
    const card = await screen.findByRole('listitem');
    await user.type(within(card).getByLabelText(/سعر الكيلو/), '2');
    await user.click(within(card).getByRole('button', { name: 'تسعير' }));
    await user.click(await within(card).findByRole('button', { name: 'إعادة التحميل' }));
    await user.type(await within(card).findByLabelText(/سعر الكيلو/), '3');
    await user.click(within(card).getByRole('button', { name: 'تسعير' }));
    await waitFor(() => { expect(sent).toEqual([4, 5]); });
  });

  it('shows a table with the same fields on a laptop', async () => {
    setViewport(1366);
    serve([row(1)]);
    renderAppAs('accountant', '/review-queue');
    const table = await screen.findByRole('table', { name: 'عمليات الخروج بانتظار المراجعة' });
    expect(within(table).getByRole('columnheader', { name: 'الوزن (كجم)' })).toBeInTheDocument();
  });

  it('says so when nothing waits', async () => {
    serve([]);
    renderAppAs('accountant', '/review-queue');
    expect(await screen.findByText('لا توجد عمليات بانتظار المراجعة')).toBeInTheDocument();
  });
});

describe('Review badge', () => {
  it('is not asked for and not shown to a Data entry clerk, and the queue page is not reachable', async () => {
    const calls: string[] = [];
    server.use(
      http.get('/api/review-queue/count', () => { calls.push('count'); return HttpResponse.json({ count: 5 }); }),
      http.get('/api/review-queue', () => { calls.push('queue'); return HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 }); }),
      http.get('/api/entries', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 })),
      http.get('/api/sellers', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 200 })),
      http.get('/api/potato-types', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 200 })),
    );
    renderAppAs('clerk', '/review-queue');
    expect(await screen.findByRole('heading', { name: 'دخول' })).toBeInTheDocument();
    expect(screen.queryByTestId('review-badge')).not.toBeInTheDocument();
    expect(screen.queryByText(/بانتظار المراجعة/)).not.toBeInTheDocument();
    expect(calls).toEqual([]);
  });

  it('shows the count to staff and picks up a new Exit on the next refresh without reloading', async () => {
    let count = 1;
    server.use(
      http.get('/api/review-queue/count', () => HttpResponse.json({ count })),
      http.get('/api/entries', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 50 })),
      http.get('/api/sellers', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 200 })),
      http.get('/api/potato-types', () => HttpResponse.json({ items: [], total: 0, page: 1, page_size: 200 })),
    );
    renderAppAs('accountant', '/entries');
    expect((await screen.findAllByTestId('review-badge'))[0]).toHaveTextContent('١');
    count = 4;
    window.dispatchEvent(new Event('focus'));
    await waitFor(() => { expect(screen.getAllByTestId('review-badge')[0]).toHaveTextContent('٤'); });
  });
});
