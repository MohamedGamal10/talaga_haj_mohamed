import { Alert, Button, Group, Stack, Text, TextInput } from '@mantine/core';
import { IconAlertCircle, IconCircleCheck, IconCurrencyPound, IconRefresh } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { api } from '../api/client';
import { errorMessage, isApiError } from '../api/errors';
import { useApiQuery, useReference, type Page } from '../api/query';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { liveTotal } from '../exits/liveTotal';
import { ReviewChip } from '../exits/ReviewChip';
import type { Exit } from '../exits/exitTypes';
import { formatDate, formatMoney, formatNumber, parseNumber } from '../format';
import { Pagination } from '../lists/Pagination';
import { PAGE_SIZE } from '../lists/useUrlList';
import './review.css';

type Values = Record<string, string | number | null>;
interface QueueExit extends Exit { changes?: { old: Values; new: Values } }

const FIELDS: [key: string, label: string, show: (v: string | number | null, names: Names) => string][] = [
  ['buyer_id', 'المشتري', (v, n) => n.buyers.get(Number(v)) ?? '—'],
  ['seller_id', 'البائع', (v, n) => n.sellers.get(Number(v)) ?? '—'],
  ['potato_type_id', 'النوع', (v, n) => n.types.get(Number(v)) ?? '—'],
  ['weight', 'الوزن (كجم)', (v) => formatNumber(Number(v))],
  ['sacks_count', 'الأكياس (عدد)', (v) => formatNumber(Number(v))],
  ['chamber_number', 'العنبر', (v) => formatNumber(Number(v))],
  ['date', 'التاريخ', (v) => formatDate(String(v))],
  ['price_per_unit', 'سعر الكيلو (جنيه)', (v) => (v == null ? '—' : formatMoney(v))],
  ['notes', 'ملاحظات', (v) => (v == null || v === '' ? '—' : String(v))],
];
interface Names { buyers: Map<number, string>; sellers: Map<number, string>; types: Map<number, string> }

/** «old → new» for each field the clerk changed since the last review. */
function Changes({ changes, names }: { changes: NonNullable<QueueExit['changes']>; names: Names }) {
  const rows = FIELDS.filter(([key]) => String(changes.old[key] ?? null) !== String(changes.new[key] ?? null));
  if (rows.length === 0) return null;
  return (
    <ul className="review-changes" aria-label="التعديلات">
      {rows.map(([key, label, show]) => (
        <li key={key}>
          <span className="review-changes-label">{label}:</span>{' '}
          <bdi>{show(changes.old[key] ?? null, names)}</bdi> ← <bdi><strong>{show(changes.new[key] ?? null, names)}</strong></bdi>
        </li>
      ))}
    </ul>
  );
}

/** The action area of one Exit: a price field for «تسعير», or «تأكيد» / «تعديل السعر» when it was edited again. */
function ReviewActions({ exit, onDone }: { exit: QueueExit; onDone: (message: string) => void }) {
  const edited = exit.review_status === 'awaiting_edited';
  const [pricing, setPricing] = useState(!edited);
  const [price, setPrice] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [stale, setStale] = useState(false);
  const [busy, setBusy] = useState(false);
  const queryClient = useQueryClient();

  const refresh = () => Promise.all([
    queryClient.invalidateQueries({ queryKey: ['/api/review-queue'] }),
    queryClient.invalidateQueries({ queryKey: ['/api/exits'] }),
  ]);

  /** After a stale_version: fetch the fresh rows and put this card back to its price form (a changed version remounts it, see `key`). */
  const reload = async () => {
    await refresh();
    setStale(false);
    setPrice('');
    setPricing(!edited);
  };

  const act = async (path: 'price' | 'confirm', body: object, message: string) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/exits/${String(exit.id)}/${path}`, { ...body, version: exit.version });
      onDone(message);
      await refresh();
    } catch (e) {
      if (isApiError(e, 'stale_version')) setStale(true);
      else setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const value = parseNumber(price);
  const total = liveTotal(String(exit.weight), price);
  const invalid = !(value > 0);

  if (stale) {
    return (
      <Alert color="amber" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">
        <Text>تم تعديل هذه العملية من مستخدم آخر. أعد التحميل لرؤية آخر نسخة.</Text>
        <Group mt="xs"><Button variant="default" leftSection={<IconRefresh size={18} aria-hidden />} onClick={() => { void reload(); }}>إعادة التحميل</Button></Group>
      </Alert>
    );
  }
  return (
    <Stack gap="xs" className="review-actions">
      {edited && exit.price_per_unit != null && <Text>السعر الحالي: <bdi>{formatMoney(exit.price_per_unit)}</bdi> جنيه للكيلو</Text>}
      {pricing && (
        <form
          className="review-price-form" noValidate
          onSubmit={(ev) => { ev.preventDefault(); if (!invalid) void act('price', { price_per_unit: value }, 'تم التسعير'); }}
        >
          <TextInput
            label="سعر الكيلو (جنيه)" inputMode="decimal" value={price} size="md"
            onChange={(ev) => { setPrice(ev.currentTarget.value); }}
            error={price !== '' && invalid ? 'السعر يجب أن يكون أكبر من صفر' : undefined}
          />
          <Text aria-live="polite" className="review-total">{total ? `الإجمالي: ${total} جنيه` : ' '}</Text>
          <Button type="submit" className="review-btn-price" leftSection={<IconCurrencyPound size={20} aria-hidden />} loading={busy} disabled={invalid}>تسعير</Button>
        </form>
      )}
      {edited && (
        <Group gap="sm">
          <Button className="review-btn-confirm" leftSection={<IconCircleCheck size={20} aria-hidden />} loading={busy} onClick={() => { void act('confirm', {}, 'تم التأكيد'); }}>تأكيد</Button>
          {!pricing && <Button variant="default" onClick={() => { setPricing(true); }}>تعديل السعر</Button>}
        </Group>
      )}
      {error && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">{error}</Alert>}
    </Stack>
  );
}

/** Every Exit awaiting review, oldest first. Admin and Accountant only (the page is not in a clerk's menu and the server refuses them). */
export function ReviewQueuePage() {
  const [page, setPage] = useState(1);
  const list = useApiQuery<Page<QueueExit>>('/api/review-queue', { page, page_size: PAGE_SIZE });
  const buyers = useReference('/api/buyers');
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const names: Names = { buyers: buyers.names, sellers: sellers.names, types: types.names };
  const [done, setDone] = useState<string | null>(null);

  const columns: Column<QueueExit>[] = [
    { key: 'date', header: 'التاريخ', render: (e) => <>{formatDate(e.date)}<div><ReviewChip status={e.review_status} /></div></> },
    { key: 'seller', header: 'البائع', render: (e) => e.seller_name },
    { key: 'buyer', header: 'المشتري', render: (e) => e.buyer_name },
    { key: 'type', header: 'النوع', render: (e) => e.potato_type_name },
    { key: 'weight', header: 'الوزن (كجم)', numeric: true, render: (e) => formatNumber(e.weight) },
    { key: 'sacks', header: 'الأكياس (عدد)', numeric: true, render: (e) => formatNumber(e.sacks_count) },
    { key: 'chamber', header: 'العنبر', numeric: true, render: (e) => formatNumber(e.chamber_number) },
    {
      key: 'review', header: 'المراجعة',
      render: (e) => (
        <>
          {e.changes && <Changes changes={e.changes} names={names} />}
          <ReviewActions key={`${String(e.id)}-${String(e.version)}`} exit={e} onDone={setDone} />
        </>
      ),
    },
  ];

  return (
    <Stack gap="md">
      {done && (
        <Alert className={done === 'تم التأكيد' ? 'review-ok-confirm' : 'review-ok-price'} icon={<IconCircleCheck size={20} aria-hidden />} role="status" withCloseButton closeButtonLabel="إغلاق" onClose={() => { setDone(null); }}>
          {done}
        </Alert>
      )}
      {list.isError && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">{errorMessage(list.error)}</Alert>}
      <ResponsiveTable
        label="عمليات الخروج بانتظار المراجعة" columns={columns} rows={list.data?.items ?? []} rowKey={(e) => e.id}
        loading={list.isPending} empty={{ text: 'لا توجد عمليات بانتظار المراجعة' }}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
    </Stack>
  );
}
