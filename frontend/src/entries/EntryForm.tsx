import { Alert, SimpleGrid, Stack, Textarea, TextInput } from '@mantine/core';
import { Controller } from 'react-hook-form';
import type { z } from 'zod';
import { useReference } from '../api/query';
import type { components } from '../api/schema';
import { numberToInput } from '../format';
import { AddFromFormSelect } from '../forms/AddFromForm';
import { DateField } from '../forms/DateField';
import { FormShell } from '../forms/FormShell';
import { SaveOverrideDialog, SaveStatus } from '../forms/RecordFormParts';
import { useRecordForm } from '../forms/useRecordForm';
import { entrySchema } from './entrySchema';

type Entry = components['schemas']['EntryOut'];
type EntryInput = z.input<typeof entrySchema>;

const EMPTY: EntryInput = { seller_id: '', potato_type_id: '', chamber_number: '', weight: '', sacks_count: '', truck_number: '', date: '', notes: '' };

function valuesOf(entry: Entry): EntryInput {
  return {
    seller_id: String(entry.seller_id), potato_type_id: String(entry.potato_type_id), chamber_number: numberToInput(entry.chamber_number),
    weight: numberToInput(entry.weight), sacks_count: numberToInput(entry.sacks_count), truck_number: entry.truck_number ?? '',
    date: entry.date, notes: entry.notes ?? '',
  };
}

/**
 * Add (no `entry`) or edit an Entry. Mount it while it is open: closing unmounts it, so each opening starts fresh.
 * An Admin's edit that would leave Stock below zero asks for the Stock override (same dialog as an Exit).
 * Add: the form stays open and empty after «حفظ» with «تم الحفظ». Edit: sends `version`, closes when saved.
 */
export function EntryForm({ entry, onClose }: { entry?: Entry; onClose: () => void }) {
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const { form, submit, saving, failure, saved, warnings, reload, asking, confirmOverride, dismissOverride } = useRecordForm({
    schema: entrySchema, record: entry, endpoint: '/api/entries', invalidate: ['/api/entries'], empty: EMPTY, valuesOf, onClose,
  });

  const { errors } = form.formState;

  return (
    <>
    <FormShell
      opened onClose={onClose} title={entry ? 'تعديل دخول' : 'إضافة دخول'} onSubmit={submit} saving={saving} failure={failure}
      onReload={() => { void reload(); }} listPath="/entries"
      status={<SaveStatus saved={saved} warnings={warnings} />}
    >
      <Stack gap="md">
        <Controller control={form.control} name="seller_id" render={({ field }) => (
          <AddFromFormSelect kind="seller" label="البائع" withAsterisk items={sellers.items} value={field.value}
            onChange={field.onChange} onBlur={field.onBlur} error={errors.seller_id?.message} />
        )} />
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
          <Controller control={form.control} name="potato_type_id" render={({ field }) => (
            <AddFromFormSelect kind="potato_type" label="النوع" withAsterisk items={types.items} value={field.value}
              onChange={field.onChange} onBlur={field.onBlur} error={errors.potato_type_id?.message} />
          )} />
          <TextInput label="العنبر" withAsterisk inputMode="numeric" autoComplete="off" {...form.register('chamber_number')} error={errors.chamber_number?.message} />
          <TextInput label="الوزن (كجم)" withAsterisk inputMode="decimal" autoComplete="off" {...form.register('weight')} error={errors.weight?.message} />
          <TextInput label="الأكياس (عدد)" withAsterisk inputMode="numeric" autoComplete="off" {...form.register('sacks_count')} error={errors.sacks_count?.message} />
          <TextInput label="رقم السيارة" autoComplete="off" {...form.register('truck_number')} error={errors.truck_number?.message} />
          <Controller control={form.control} name="date" render={({ field }) => (
            <DateField label="التاريخ" withAsterisk value={field.value || null} onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={errors.date?.message} />
          )} />
        </SimpleGrid>
        <Textarea label="ملاحظات" size="md" autosize minRows={2} {...form.register('notes')} error={errors.notes?.message} />
        {errors.root?.message && <Alert color="red" role="alert">{errors.root.message}</Alert>}
      </Stack>
    </FormShell>
    <SaveOverrideDialog asking={asking} onConfirm={confirmOverride} onClose={dismissOverride} />
    </>
  );
}
