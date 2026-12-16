import { Button, Group, Modal, Select, Stack, Text } from '@mantine/core';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { toArabicDigits } from '../format';
import { CLOSE } from './FormShell';

/** What can be added from inside a form. */
export type AddKind = 'seller' | 'buyer' | 'potato_type';

const KIND = {
  seller: { path: '/api/sellers', refs: '/api/sellers', ask: 'يوجد بائع بنفس الاسم، هل تريد المتابعة؟' },
  buyer: { path: '/api/buyers', refs: '/api/buyers', ask: 'يوجد مشتري بنفس الاسم، هل تريد المتابعة؟' },
  potato_type: { path: '/api/potato-types', refs: '/api/potato-types', ask: null },
} as const;

interface Named { id: number; name: string }
interface Match extends Named { phone?: string | null }

const ADD = '__add__';

/** Same idea as the server's name normalization, only to hide «إضافة» for a Potato type already in the list. */
const plain = (s: string) => s.trim().replace(/\s+/g, ' ').toLowerCase();

export interface AddFromFormSelectProps {
  kind: AddKind;
  label: string;
  items: Named[];
  /** The selected id as text, '' for none. */
  value: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  error?: string;
  withAsterisk?: boolean;
}

/**
 * The searchable list that every form uses for a Seller, a Buyer or a Potato type. When the typed name is not in the list,
 * the list ends with «إضافة "…" جديد»: choosing it saves the record (the server decides who may) and selects it, without leaving the form.
 * A Seller or Buyer whose name exists is confirmed first (GET name-check; «لا» saves nothing).
 * A Potato type with an existing name shows the server's refusal under the field.
 */
export function AddFromFormSelect({ kind, label, items, value, onChange, onBlur, error, withAsterisk }: AddFromFormSelectProps) {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [added, setAdded] = useState<Named[]>([]); // until the refreshed list arrives
  const [adding, setAdding] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<{ name: string; matches: Match[] } | null>(null);

  const all = [...items, ...added.filter((a) => !items.some((i) => i.id === a.id))];
  const typed = search.trim();
  // Potato type names are unique, so an existing one is simply picked; two Sellers (or Buyers) may share a name, so «إضافة» stays.
  const exists = kind === 'potato_type' && all.some((i) => plain(i.name) === plain(typed));
  const data = [
    ...all.map((i) => ({ value: String(i.id), label: i.name })),
    ...(typed && !exists ? [{ value: ADD, label: `إضافة "${typed}" جديد` }] : []),
  ];

  const save = async (name: string) => {
    setAdding(true);
    setProblem(null);
    try {
      const row = await api.post<Named>(KIND[kind].path, { name });
      setAdded((prev) => [...prev, { id: row.id, name: row.name }]);
      await queryClient.invalidateQueries({ queryKey: [KIND[kind].refs] });
      setSearch(row.name);
      onChange(String(row.id));
    } catch (e) {
      setProblem(errorMessage(e));
    } finally {
      setAdding(false);
      setConfirm(null);
    }
  };

  const choose = async (name: string) => {
    if (adding) return;
    if (KIND[kind].ask === null) { await save(name); return; }
    setAdding(true);
    setProblem(null);
    try {
      const check = await api.get<{ duplicate: boolean; matches: Match[] }>(`${KIND[kind].path}/name-check`, { query: { name } });
      if (check.duplicate) { setConfirm({ name, matches: check.matches }); setAdding(false); return; }
    } catch (e) {
      setProblem(errorMessage(e));
      setAdding(false);
      return;
    }
    setAdding(false);
    await save(name);
  };

  return (
    <>
      <Select
        label={label} withAsterisk={withAsterisk} searchable nothingFoundMessage="لا توجد نتائج" data={data}
        value={value || null} searchValue={search} onSearchChange={setSearch} disabled={adding && !confirm}
        filter={({ options }) => options.filter((o) => 'value' in o && (o.value === ADD || o.label.toLowerCase().includes(typed.toLowerCase())))}
        onChange={(v) => {
          if (v === ADD) { void choose(typed); return; }
          setProblem(null);
          onChange(v ?? '');
        }}
        onBlur={onBlur} error={problem ?? error}
      />
      <Modal opened={confirm !== null} onClose={() => { setConfirm(null); }} title="تنبيه" zIndex={1000} closeButtonProps={CLOSE} centered>
        <Stack gap="md">
          <Text role="alert">{KIND[kind].ask}</Text>
          {confirm?.matches.map((m) => (
            <Text key={m.id} size="sm" c="dimmed">{m.name}{m.phone ? ` - ${toArabicDigits(m.phone)}` : ''}</Text>
          ))}
          <Group grow>
            <Button variant="default" onClick={() => { setConfirm(null); setSearch(''); }}>لا</Button>
            <Button loading={adding} onClick={() => { if (confirm) void save(confirm.name); }}>نعم</Button>
          </Group>
        </Stack>
      </Modal>
    </>
  );
}
