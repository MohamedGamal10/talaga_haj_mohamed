import { Alert, Select, SimpleGrid, Stack, Textarea, TextInput } from '@mantine/core';
import { IconCheck } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Controller } from 'react-hook-form';
import type { z } from 'zod';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useReference } from '../api/query';
import type { components } from '../api/schema';
import { numberToInput } from '../format';
import { DateField } from '../forms/DateField';
import { todayIso } from '../forms/fields';
import { FormShell } from '../forms/FormShell';
import { useServerForm } from '../forms/useServerForm';
import { entrySchema } from './entrySchema';
import { readLastUsed, writeLastUsed } from './lastUsed';

type Entry = components['schemas']['EntryOut'];
type Values = z.input<typeof entrySchema>;

const EMPTY: Values = { seller_id: '', potato_type_id: '', chamber_number: '', weight: '', sacks_count: '', truck_number: '', date: '', notes: '' };

function valuesOf(entry: Entry): Values {
  return {
    seller_id: String(entry.seller_id), potato_type_id: String(entry.potato_type_id), chamber_number: numberToInput(entry.chamber_number),
    weight: numberToInput(entry.weight), sacks_count: numberToInput(entry.sacks_count), truck_number: entry.truck_number ?? '',
    date: entry.date, notes: entry.notes ?? '',
  };
}

/** A new record starts with today and the last Chamber and Potato type used on this device (the Seller is never guessed). */
function newValues(): Values {
  const last = readLastUsed();
  return { ...EMPTY, date: todayIso(), potato_type_id: last ? String(last.potatoTypeId) : '', chamber_number: last ? numberToInput(last.chamber) : '' };
}

/**
 * Add (no `entry`) or edit an Entry. Mount it while it is open: closing unmounts it, so each opening starts fresh.
 * Add: the form stays open and empty after «حفظ» with «تم الحفظ». Edit: sends `version`, closes when saved.
 */
export function EntryForm({ entry, onClose }: { entry?: Entry; onClose: () => void }) {
  const queryClient = useQueryClient();
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const [version, setVersion] = useState(entry?.version ?? 0);
  const [saved, setSaved] = useState(false);

  const { form, submit, saving, failure, clearFailure } = useServerForm({
    schema: entrySchema,
    defaultValues: entry ? valuesOf(entry) : newValues(),
    onSubmit: async (values, f) => {
      if (entry) {
        await api.put(`/api/entries/${String(entry.id)}`, { ...values, version });
        await queryClient.invalidateQueries({ queryKey: ['/api/entries'] });
        onClose();
        return;
      }
      await api.post('/api/entries', values);
      writeLastUsed({ chamber: values.chamber_number, potatoTypeId: values.potato_type_id });
      await queryClient.invalidateQueries({ queryKey: ['/api/entries'] });
      f.reset({ ...EMPTY, date: todayIso(), potato_type_id: String(values.potato_type_id), chamber_number: numberToInput(values.chamber_number) });
      setSaved(true);
    },
  });

  // «تم الحفظ» goes away as soon as the next record is touched.
  useEffect(() => {
    const sub = form.watch(() => { setSaved(false); });
    return () => { sub.unsubscribe(); };
  }, [form]);

  const reload = async () => {
    if (!entry) return;
    try {
      const fresh = await api.get<Entry>(`/api/entries/${String(entry.id)}`);
      form.reset(valuesOf(fresh));
      setVersion(fresh.version);
      clearFailure();
    } catch (error) {
      form.setError('root', { message: errorMessage(error) });
    }
  };

  const { errors } = form.formState;
  const options = (items: { id: number; name: string }[]) => items.map((i) => ({ value: String(i.id), label: i.name }));

  return (
    <FormShell
      opened onClose={onClose} title={entry ? 'تعديل دخول' : 'إضافة دخول'} onSubmit={submit} saving={saving} failure={failure}
      onReload={() => { void reload(); }} listPath="/entries"
      status={saved && <Alert color="stock" icon={<IconCheck size={20} aria-hidden />} role="status" className="fs-status">تم الحفظ</Alert>}
    >
      <Stack gap="md">
        <Controller control={form.control} name="seller_id" render={({ field }) => (
          <Select label="البائع" withAsterisk data={options(sellers.items)} nothingFoundMessage="لا توجد نتائج" value={field.value || null}
            onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={errors.seller_id?.message} />
        )} />
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
          <Controller control={form.control} name="potato_type_id" render={({ field }) => (
            <Select label="النوع" withAsterisk data={options(types.items)} nothingFoundMessage="لا توجد نتائج" value={field.value || null}
              onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={errors.potato_type_id?.message} />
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
  );
}
