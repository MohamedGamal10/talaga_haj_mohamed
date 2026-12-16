import { Alert, Button, Group, Stack } from '@mantine/core';
import { IconAlertCircle, IconPencil, IconPlus, IconTrash } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { lazy, Suspense, useState } from 'react';
import { api } from '../api/client';
import { ConfirmDelete } from '../forms/ConfirmDelete';
import { RowMenu } from '../forms/RowMenu';
import { exitActions } from './exitRules';
import type { Exit } from './exitTypes';
import { useApiQuery, type Page } from '../api/query';
import { errorMessage } from '../api/errors';
import { useAuth } from '../auth/AuthProvider';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { formatDate, formatMoney, formatNumber } from '../format';
import { EXIT_FILTER_KEYS, ListFilters } from '../lists/ListFilters';
import { Pagination } from '../lists/Pagination';
import { PAGE_SIZE, useUrlList } from '../lists/useUrlList';
import { ReviewChip } from './ReviewChip';

const ExitForm = lazy(() => import('./ExitForm').then((m) => ({ default: m.ExitForm })));

/** `new` = the add form; an Exit = edit it; null = closed. */
type Editing = 'new' | Exit | null;

const money = (value: string | number | null | undefined) => (value == null ? '—' : formatMoney(value));

/** Exits, newest first. Money columns are added for Admin and Accountant only; the server withholds them from a clerk too. */
export function ExitsPage() {
  const { state } = useAuth();
  const staff = state.status === 'signedIn' && state.user.role !== 'clerk';
  const { filters, page, setFilters, setPage, activeCount } = useUrlList(EXIT_FILTER_KEYS);
  const list = useApiQuery<Page<Exit>>('/api/exits', { page, page_size: PAGE_SIZE, ...filters });

  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Editing>(null);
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
      { key: 'price', header: 'سعر الكيلو (جنيه)', numeric: true, render: (e: Exit) => money(e.price_per_unit) },
      { key: 'total', header: 'الإجمالي (جنيه)', numeric: true, render: (e: Exit) => money(e.total_price) },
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
        rowActions={(e) => {
          if (state.status !== 'signedIn') return null;
          const can = exitActions(state.user, e);
          return (
            <RowMenu label="خيارات" items={[
              ...(can.edit ? [{ label: 'تعديل', icon: <IconPencil size={18} aria-hidden />, onClick: () => { setEditing(e); } }] : []),
              ...(can.delete ? [{ label: 'حذف', icon: <IconTrash size={18} aria-hidden />, danger: true, onClick: () => { setDeleting(e); } }] : []),
            ]} />
          );
        }}
        empty={{
          text: filtered ? 'لا توجد عمليات خروج مطابقة' : 'لا توجد عمليات خروج بعد',
          action: filtered ? <Button variant="default" onClick={() => { setFilters(Object.fromEntries(EXIT_FILTER_KEYS.map((k) => [k, '']))); }}>مسح التصفية</Button> : undefined,
        }}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
      {editing && (
        <Suspense fallback={null}>
          <ExitForm key={editing === 'new' ? 'new' : editing.id} exit={editing === 'new' ? undefined : editing} onClose={() => { setEditing(null); }} />
        </Suspense>
      )}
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
