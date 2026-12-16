import { Alert, Button, Stack } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';
import { useApiQuery, type Page } from '../api/query';
import { errorMessage } from '../api/errors';
import { useAuth } from '../auth/AuthProvider';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { formatDate, formatMoney, formatNumber } from '../format';
import { EXIT_FILTER_KEYS, ListFilters } from '../lists/ListFilters';
import { Pagination } from '../lists/Pagination';
import { PAGE_SIZE, useUrlList } from '../lists/useUrlList';
import { ReviewChip } from './ReviewChip';

/** An Exit as the API sends it. The price fields exist only in what staff receive: a clerk's rows have none. */
interface Exit {
  id: number;
  buyer_name: string;
  seller_name: string;
  potato_type_name: string;
  weight: number;
  sacks_count: number;
  chamber_number: number;
  date: string;
  review_status: string;
  price_per_unit?: string | number | null;
  total_price?: string | number | null;
}

const money = (value: string | number | null | undefined) => (value == null ? '—' : formatMoney(value));

/** Exits, newest first. Money columns are added for Admin and Accountant only; the server withholds them from a clerk too. */
export function ExitsPage() {
  const { state } = useAuth();
  const staff = state.status === 'signedIn' && state.user.role !== 'clerk';
  const { filters, page, setFilters, setPage, activeCount } = useUrlList(EXIT_FILTER_KEYS);
  const list = useApiQuery<Page<Exit>>('/api/exits', { page, page_size: PAGE_SIZE, ...filters });

  const columns: Column<Exit>[] = [
    {
      key: 'date', header: 'التاريخ',
      render: (e) => (
        <>
          {formatDate(e.date)}
          {e.review_status !== 'none' && <div><ReviewChip status={e.review_status} /></div>}
        </>
      ),
    },
    { key: 'buyer', header: 'المشتري', render: (e) => e.buyer_name },
    { key: 'seller', header: 'البائع', render: (e) => e.seller_name },
    { key: 'type', header: 'النوع', render: (e) => e.potato_type_name },
    { key: 'weight', header: 'الوزن (كجم)', numeric: true, render: (e) => formatNumber(e.weight) },
    { key: 'sacks', header: 'الأكياس (عدد)', numeric: true, render: (e) => formatNumber(e.sacks_count) },
    { key: 'chamber', header: 'العنبر', numeric: true, render: (e) => formatNumber(e.chamber_number) },
    ...(staff ? [
      { key: 'price', header: 'سعر الكيلو (جنيه)', numeric: true, render: (e: Exit) => money(e.price_per_unit) },
      { key: 'total', header: 'الإجمالي (جنيه)', numeric: true, render: (e: Exit) => money(e.total_price) },
    ] : []),
  ];

  const filtered = activeCount > 0;
  return (
    <Stack gap="md">
      <ListFilters filters={filters} activeCount={activeCount} onChange={setFilters} withBuyer />
      {list.isError && (
        <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">{errorMessage(list.error)}</Alert>
      )}
      <ResponsiveTable
        label="الخروج"
        columns={columns}
        rows={list.data?.items ?? []}
        rowKey={(e) => e.id}
        loading={list.isPending}
        empty={{
          text: filtered ? 'لا توجد عمليات خروج مطابقة' : 'لا توجد عمليات خروج بعد',
          action: filtered ? <Button variant="default" onClick={() => { setFilters(Object.fromEntries(EXIT_FILTER_KEYS.map((k) => [k, '']))); }}>مسح التصفية</Button> : undefined,
        }}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
    </Stack>
  );
}
