import { Alert, Button, Group, Stack } from '@mantine/core';
import { IconAlertCircle, IconPencil, IconPlus, IconTrash } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { lazy, Suspense, useState } from 'react';
import { api } from '../api/client';
import { useAuth } from '../auth/AuthProvider';
import { ConfirmDelete } from '../forms/ConfirmDelete';
import { RowMenu } from '../forms/RowMenu';
import { entryActions } from './entryRules';
import { useApiQuery, useReference, type Page } from '../api/query';
import { errorMessage } from '../api/errors';
import type { components } from '../api/schema';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { formatDate, formatNumber } from '../format';
import { StockOverrideDialog } from '../stock/StockOverrideDialog';
import { reactToRefusal, type StockFigures } from '../stock/stockOverride';
import { ENTRY_FILTER_KEYS, ListFilters } from '../lists/ListFilters';
import { Pagination } from '../lists/Pagination';
import { PAGE_SIZE, useUrlList } from '../lists/useUrlList';

type Entry = components['schemas']['EntryOut'];
const EntryForm = lazy(() => import('./EntryForm').then((m) => ({ default: m.EntryForm })));

/** `new` = the add form; an Entry = edit it; null = closed. */
type Editing = 'new' | Entry | null;

/** Entries, newest first. The same for every role: an Entry carries no money or stock. */
export function EntriesPage() {
  const { filters, page, setFilters, setPage, activeCount } = useUrlList(ENTRY_FILTER_KEYS);
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const list = useApiQuery<Page<Entry>>('/api/entries', { page, page_size: PAGE_SIZE, ...filters });

  const { state } = useAuth();
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState<Editing>(null);
  const [deleting, setDeleting] = useState<Entry | null>(null);
  /** An Admin's delete that would leave Stock below zero: the override dialog. */
  const [overriding, setOverriding] = useState<{ entry: Entry; message: string; figures: StockFigures } | null>(null);
  const isAdmin = state.status === 'signedIn' && state.user.role === 'admin';
  const remove = async (target: Entry, override: boolean) => {
    await api.delete(`/api/entries/${String(target.id)}`, override ? { query: { override_stock: true } } : undefined);
    await queryClient.invalidateQueries({ queryKey: ['/api/entries'] });
  };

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
      <Group justify="flex-end">
        <Button leftSection={<IconPlus size={20} aria-hidden />} onClick={() => { setEditing('new'); }}>إضافة دخول</Button>
      </Group>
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
        rowActions={(e) => {
          if (state.status !== 'signedIn') return null;
          const can = entryActions(state.user, e);
          return (
            <RowMenu label="خيارات" items={[
              ...(can.edit ? [{ label: 'تعديل', icon: <IconPencil size={18} aria-hidden />, onClick: () => { setEditing(e); } }] : []),
              ...(can.delete ? [{ label: 'حذف', icon: <IconTrash size={18} aria-hidden />, danger: true, onClick: () => { setDeleting(e); } }] : []),
            ]} />
          );
        }}
        empty={{
          text: filtered ? 'لا توجد عمليات دخول مطابقة' : 'لا توجد عمليات دخول بعد',
          action: filtered ? <Button variant="default" onClick={() => { setFilters(Object.fromEntries(ENTRY_FILTER_KEYS.map((k) => [k, '']))); }}>مسح التصفية</Button> : undefined,
        }}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
      {editing && (
        <Suspense fallback={null}>
          <EntryForm key={editing === 'new' ? 'new' : editing.id} entry={editing === 'new' ? undefined : editing} onClose={() => { setEditing(null); }} />
        </Suspense>
      )}
      {deleting && (
        <ConfirmDelete
          title="حذف دخول" question="هل تريد حذف عملية الدخول هذه؟ لا يمكن التراجع."
          onConfirm={async () => {
            try {
              await remove(deleting, false);
            } catch (error) {
              const target = deleting;
              const handled = reactToRefusal(error, {
                isAdmin,
                ask: (r) => { setDeleting(null); setOverriding({ entry: target, message: r.message, figures: r.figures }); },
                weightError: () => { throw error; }, // an Accountant cannot delete an Entry: show the message
              });
              if (!handled) throw error; // the server's message stays in the dialog
            }
          }}
          onClose={() => { setDeleting(null); }}
        />
      )}
      {overriding && (
        <StockOverrideDialog
          message={overriding.message} available={overriding.figures} requested={{ label: 'الوزن المراد حذفه', weight: overriding.entry.weight }}
          onConfirm={async () => { await remove(overriding.entry, true); setOverriding(null); }}
          onClose={() => { setOverriding(null); }}
        />
      )}
    </Stack>
  );
}
