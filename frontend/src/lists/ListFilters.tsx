import { Button, Drawer, Group, Select, SimpleGrid, TextInput } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import { IconFilter } from '@tabler/icons-react';
import { useState } from 'react';
import { useReference } from '../api/query';
import { formatNumber, parseDigits } from '../format';

export const ENTRY_FILTER_KEYS = ['seller_id', 'potato_type_id', 'chamber_number', 'date_from', 'date_to'] as const;
export type EntryFilterKey = (typeof ENTRY_FILTER_KEYS)[number];
export type EntryFilters = Record<EntryFilterKey, string>;

function Fields({ value, onChange, deferChamber }: { value: EntryFilters; onChange: (patch: Partial<EntryFilters>) => void; deferChamber: boolean }) {
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const [chamberText, setChamberText] = useState(value.chamber_number);
  const [seen, setSeen] = useState(value.chamber_number);
  if (seen !== value.chamber_number) { setSeen(value.chamber_number); setChamberText(value.chamber_number); } // address changed (back button)

  const asOptions = (items: { id: number; name: string }[]) => items.map((i) => ({ value: String(i.id), label: i.name }));
  const commitChamber = (text: string) => { onChange({ chamber_number: text }); };

  return (
    <SimpleGrid cols={{ base: 1, md: 5 }} spacing="md">
      <Select label="البائع" placeholder="الكل" clearable data={asOptions(sellers.items)} value={value.seller_id || null}
        onChange={(v) => { onChange({ seller_id: v ?? '' }); }} nothingFoundMessage="لا توجد نتائج" />
      <Select label="النوع" placeholder="الكل" clearable data={asOptions(types.items)} value={value.potato_type_id || null}
        onChange={(v) => { onChange({ potato_type_id: v ?? '' }); }} nothingFoundMessage="لا توجد نتائج" />
      <TextInput label="العنبر" inputMode="numeric" value={chamberText ? formatNumber(Number(chamberText)) : ''}
        onChange={(e) => {
          const digits = parseDigits(e.currentTarget.value).replace(/\D/g, '');
          setChamberText(digits);
          if (!deferChamber) commitChamber(digits);
        }}
        onBlur={() => { if (deferChamber && chamberText !== value.chamber_number) commitChamber(chamberText); }}
        onKeyDown={(e) => { if (deferChamber && e.key === 'Enter') commitChamber(chamberText); }} />
      <TextInput label="من تاريخ" type="date" value={value.date_from} onChange={(e) => { onChange({ date_from: e.currentTarget.value }); }} />
      <TextInput label="إلى تاريخ" type="date" value={value.date_to} onChange={(e) => { onChange({ date_to: e.currentTarget.value }); }} />
    </SimpleGrid>
  );
}

/** Inline from 1024 px (applies as you choose); behind a «تصفية» drawer below that (applies with «تطبيق»). */
export function ListFilters({ filters, activeCount, onChange }: { filters: EntryFilters; activeCount: number; onChange: (patch: Partial<EntryFilters>) => void }) {
  const inline = useMediaQuery('(min-width: 64em)', false, { getInitialValueInEffect: false });
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState(filters);

  if (inline) return <Fields value={filters} onChange={onChange} deferChamber />;

  return (
    <>
      <Button variant="default" fullWidth={false} leftSection={<IconFilter size={20} aria-hidden />}
        onClick={() => { setDraft(filters); setOpen(true); }}>
        {activeCount > 0 ? `تصفية (${formatNumber(activeCount)})` : 'تصفية'}
      </Button>
      <Drawer opened={open} onClose={() => { setOpen(false); }} position="bottom" title="تصفية" size="auto">
        <Fields value={draft} onChange={(patch) => { setDraft((d) => ({ ...d, ...patch })); }} deferChamber={false} />
        <Group mt="md" grow>
          <Button onClick={() => { onChange(draft); setOpen(false); }}>تطبيق</Button>
        </Group>
      </Drawer>
    </>
  );
}
