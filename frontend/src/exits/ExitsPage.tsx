import { Alert, Button, Group, Stack } from '@mantine/core';
import { IconAlertCircle, IconPlus } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { lazy, useState } from 'react';
import { api } from '../api/client';
import { ConfirmDelete } from '../forms/ConfirmDelete';
import { exitActions } from './exitRules';
import type { Exit } from './exitTypes';
import { useApiQuery, type Page } from '../api/query';
import { errorMessage } from '../api/errors';
import { useRole } from '../auth/AuthProvider';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { formatDate, formatNumber, formatOptionalMoney } from '../format';
import { EXIT_FILTER_KEYS, ListFilters } from '../lists/ListFilters';
import { Pagination } from '../lists/Pagination';
import { EditorSlot, listEmpty, RecordRowMenu, type Editing } from '../lists/recordList';
import { PAGE_SIZE, useUrlList } from '../lists/useUrlList';
import { ReviewChip } from './ReviewChip';

const ExitForm = lazy(() => import('./ExitForm').then((m) => ({ default: m.ExitForm })));

/** Exits, newest first. Money columns are added for Admin and Accountant only; the server withholds them from a clerk too. */
export function ExitsPage() {
  const { user, isStaff: staff } = useRole();
  const { filters, page, setFilters, setPage, activeCount } = useUrlList(EXIT_FILTER_KEYS);
  const list = useApiQuery<Page<Exit>>('/api/exits', { page, page_size: PAGE_SIZE, ...filters });

  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Editing<Exit>>(null);
  const [deleting, setDeleting] = useState<Exit | null>(null);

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
      { key: 'price', header: 'سعر الكيلو (جنيه)', numeric: true, render: (e: Exit) => formatOptionalMoney(e.price_per_unit) },
      { key: 'total', header: 'الإجمالي (جنيه)', numeric: true, render: (e: Exit) => formatOptionalMoney(e.total_price) },
    ] : []),
  ];

  const filtered = activeCount > 0;
  return (
    <Stack gap="md">
      <Group justify="flex-end">
        <Button leftSection={<IconPlus size={20} aria-hidden />} onClick={() => { setEditing('new'); }}>إضافة خروج</Button>
      </Group>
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
        rowActions={(e) => user && (
          <RecordRowMenu can={exitActions(user, e)} onEdit={() => { setEditing(e); }} onDelete={() => { setDeleting(e); }} />
        )}
        empty={listEmpty(filtered, { none: 'لا توجد عمليات خروج بعد', matching: 'لا توجد عمليات خروج مطابقة' }, EXIT_FILTER_KEYS, setFilters)}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
      <EditorSlot editing={editing}>
        {(exit, key) => <ExitForm key={key} exit={exit} onClose={() => { setEditing(null); }} />}
      </EditorSlot>
      {deleting && (
        <ConfirmDelete
          title="حذف خروج" question="هل تريد حذف عملية الخروج هذه؟ لا يمكن التراجع."
          onConfirm={async () => {
            await api.delete(`/api/exits/${String(deleting.id)}`);
            await queryClient.invalidateQueries({ queryKey: ['/api/exits'] });
            await queryClient.invalidateQueries({ queryKey: ['/api/review-queue'] });
          }}
          onClose={() => { setDeleting(null); }}
        />
      )}
    </Stack>
  );
}
