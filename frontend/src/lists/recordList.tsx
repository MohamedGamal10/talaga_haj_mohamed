import { Button } from '@mantine/core';
import { IconPencil, IconTrash } from '@tabler/icons-react';
import { Suspense, type ReactNode } from 'react';
import { RowMenu } from '../forms/RowMenu';
import type { RowActions } from '../forms/rowRules';

/** `new` = the add form; a record = edit it; null = closed. */
export type Editing<T> = 'new' | T | null;

/** The ⋮ menu of a row: «تعديل» and «حذف», each only when allowed. */
export function RecordRowMenu({ can, onEdit, onDelete }: { can: RowActions; onEdit: () => void; onDelete: () => void }) {
  return (
    <RowMenu label="خيارات" items={[
      ...(can.edit ? [{ label: 'تعديل', icon: <IconPencil size={18} aria-hidden />, onClick: onEdit }] : []),
      ...(can.delete ? [{ label: 'حذف', icon: <IconTrash size={18} aria-hidden />, danger: true, onClick: onDelete }] : []),
    ]} />
  );
}

/** What an empty list says: with a filter on, «مسح التصفية» clears every filter key. */
export function listEmpty<K extends string>(
  filtered: boolean, text: { none: string; matching: string }, filterKeys: readonly K[], setFilters: (patch: Record<K, string>) => void,
): { text: string; action?: ReactNode } {
  return {
    text: filtered ? text.matching : text.none,
    action: filtered
      ? <Button variant="default" onClick={() => { setFilters(Object.fromEntries(filterKeys.map((k) => [k, ''])) as Record<K, string>); }}>مسح التصفية</Button>
      : undefined,
  };
}

/** The lazy add/edit form of a list page: nothing while closed, the form (fresh for each record) once opened. */
export function EditorSlot<T extends { id: number }>({ editing, children }: { editing: Editing<T>; children: (record: T | undefined, key: string) => ReactNode }) {
  if (!editing) return null;
  const record = editing === 'new' ? undefined : editing;
  return <Suspense fallback={null}>{children(record, record ? String(record.id) : 'new')}</Suspense>;
}
