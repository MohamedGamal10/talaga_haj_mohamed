import { Alert, Button, Group, Stack, TextInput } from '@mantine/core';
import { IconAlertCircle, IconPencil, IconPlus, IconSearch, IconTrash } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { lazy, Suspense, useState } from 'react';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useReference } from '../api/query';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { toArabicDigits } from '../format';
import { ConfirmDelete } from '../forms/ConfirmDelete';
import { RowMenu } from '../forms/RowMenu';
import type { Kind, Row } from './kinds';

const BasicForm = lazy(() => import('./BasicForm').then((m) => ({ default: m.BasicForm })));

const plain = (s: string) => s.trim().replace(/\s+/g, ' ').toLowerCase();

/** One tab: search, the list, «إضافة», and edit/delete in the ⋮ menu. The page is for Admin and Accountant, who may do all of it (the server still decides). */
export function BasicList({ kind }: { kind: Kind }) {
  const queryClient = useQueryClient();
  const list = useReference(kind.path);
  const [search, setSearch] = useState('');
  const [editing, setEditing] = useState<'new' | Row | null>(null);
  const [deleting, setDeleting] = useState<Row | null>(null);

  const rows: Row[] = (list.items as Row[]).filter((r) => {
    const q = plain(search);
    return !q || plain(r.name).includes(q) || (r.phone ?? '').includes(q.replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660)));
  });

  const columns: Column<Row>[] = [
    { key: 'name', header: 'الاسم', render: (r) => r.name },
    ...(kind.hasPhone ? [{ key: 'phone', header: 'الهاتف', render: (r: Row) => (r.phone ? toArabicDigits(r.phone) : '—') }] : []),
  ];

  return (
    <Stack gap="md">
      <Group justify="space-between" align="flex-end" wrap="wrap">
        <TextInput label={kind.searchLabel} placeholder="ابحث بالاسم" leftSection={<IconSearch size={18} aria-hidden />} value={search}
          onChange={(e) => { setSearch(e.currentTarget.value); }} style={{ flex: '1 1 14rem', maxInlineSize: '24rem' }} />
        <Button leftSection={<IconPlus size={20} aria-hidden />} onClick={() => { setEditing('new'); }}>{kind.addLabel}</Button>
      </Group>
      {list.isError && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">{errorMessage(list.error)}</Alert>}
      <ResponsiveTable
        label={kind.tab} columns={columns} rows={rows} rowKey={(r) => r.id} loading={list.isPending}
        rowActions={(r) => (
          <RowMenu label="خيارات" items={[
            { label: 'تعديل', icon: <IconPencil size={18} aria-hidden />, onClick: () => { setEditing(r); } },
            { label: 'حذف', icon: <IconTrash size={18} aria-hidden />, danger: true, onClick: () => { setDeleting(r); } },
          ]} />
        )}
        empty={{ text: search ? kind.empty : kind.none }}
      />
      {editing && (
        <Suspense fallback={null}>
          <BasicForm key={editing === 'new' ? 'new' : editing.id} kind={kind} row={editing === 'new' ? undefined : editing} onClose={() => { setEditing(null); }} />
        </Suspense>
      )}
      {deleting && (
        <ConfirmDelete
          title={kind.deleteTitle} question={`${kind.deleteQuestion} (${deleting.name})`}
          onConfirm={async () => { await api.delete(`${kind.path}/${String(deleting.id)}`); await queryClient.invalidateQueries({ queryKey: [kind.path] }); }}
          onClose={() => { setDeleting(null); }}
        />
      )}
    </Stack>
  );
}
