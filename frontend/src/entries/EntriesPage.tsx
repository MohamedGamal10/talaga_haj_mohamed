import { Alert, Button, Stack } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';
import { useApiQuery, useReference, type Page } from '../api/query';
import { errorMessage } from '../api/errors';
import type { components } from '../api/schema';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { formatDate, formatNumber } from '../format';
import { ENTRY_FILTER_KEYS, ListFilters } from '../lists/ListFilters';
import { Pagination } from '../lists/Pagination';
import { PAGE_SIZE, useUrlList } from '../lists/useUrlList';

type Entry = components['schemas']['EntryOut'];

/** Entries, newest first. The same for every role: an Entry carries no money or stock. */
export function EntriesPage() {
  const { filters, page, setFilters, setPage, activeCount } = useUrlList(ENTRY_FILTER_KEYS);
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const list = useApiQuery<Page<Entry>>('/api/entries', { page, page_size: PAGE_SIZE, ...filters });

  const columns: Column<Entry>[] = [
    { key: 'date', header: 'التاريخ', render: (e) => formatDate(e.date) },
    { key: 'seller', header: 'البائع', render: (e) => sellers.names.get(e.seller_id) ?? '—' },
    { key: 'type', header: 'النوع', render: (e) => types.names.get(e.potato_type_id) ?? '—' },
    { key: 'weight', header: 'الوزن (كجم)', numeric: true, render: (e) => formatNumber(e.weight) },
    { key: 'sacks', header: 'الأكياس (عدد)', numeric: true, render: (e) => formatNumber(e.sacks_count) },
    { key: 'chamber', header: 'العنبر', numeric: true, render: (e) => formatNumber(e.chamber_number) },
  ];

  const filtered = activeCount > 0;
  return (
    <Stack gap="md">
      <ListFilters filters={filters} activeCount={activeCount} onChange={setFilters} />
      {list.isError && (
        <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">{errorMessage(list.error)}</Alert>
      )}
      <ResponsiveTable
        label="الدخول"
        columns={columns}
        rows={list.data?.items ?? []}
        rowKey={(e) => e.id}
        loading={list.isPending}
        empty={{
          text: filtered ? 'لا توجد عمليات دخول مطابقة' : 'لا توجد عمليات دخول بعد',
          action: filtered ? <Button variant="default" onClick={() => { setFilters(Object.fromEntries(ENTRY_FILTER_KEYS.map((k) => [k, '']))); }}>مسح التصفية</Button> : undefined,
        }}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
    </Stack>
  );
}
