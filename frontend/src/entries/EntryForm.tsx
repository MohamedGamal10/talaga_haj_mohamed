import { Alert, SimpleGrid, Stack, Textarea, TextInput } from '@mantine/core';
import { IconCheck } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Controller, type UseFormReturn } from 'react-hook-form';
import type { z } from 'zod';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useReference } from '../api/query';
import type { components } from '../api/schema';
import { numberToInput } from '../format';
import { AddFromFormSelect } from '../forms/AddFromForm';
import { DateField } from '../forms/DateField';
import { todayIso } from '../forms/fields';
import { FormShell } from '../forms/FormShell';
import { useServerForm } from '../forms/useServerForm';
import { useAuth } from '../auth/AuthProvider';
import { StockOverrideDialog } from '../stock/StockOverrideDialog';
import { StockWarnings } from '../stock/StockWarnings';
import { reactToRefusal, type StockFigures } from '../stock/stockOverride';
import { entrySchema } from './entrySchema';
import { readLastUsed, writeLastUsed } from './lastUsed';

type Entry = components['schemas']['EntryOut'];
type Values = z.input<typeof entrySchema>;
type Output = z.output<typeof entrySchema>;
/** What the server answers to a save: `warnings` (sacks over Stock after an edit) and the new `version`. */
interface Saved { version?: number; warnings?: string[] }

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
 * An Admin's edit that would leave Stock below zero asks for the Stock override (same dialog as an Exit).
 * Add: the form stays open and empty after «حفظ» with «تم الحفظ». Edit: sends `version`, closes when saved.
 */
export function EntryForm({ entry, onClose }: { entry?: Entry; onClose: () => void }) {
  const queryClient = useQueryClient();
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const [version, setVersion] = useState(entry?.version ?? 0);
  const [saved, setSaved] = useState(false);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [asking, setAsking] = useState<{ message: string; figures: StockFigures; values: Output } | null>(null);
  const { state } = useAuth();
  const isAdmin = state.status === 'signedIn' && state.user.role === 'admin';

  /** Sends the Entry (the same request again with `override_stock` after the Admin confirmed). Throws on failure. */
  const save = async (values: Output, override: boolean, f: UseFormReturn<Values, unknown, Output>) => {
    const body = override ? { ...values, override_stock: true } : values;
    const result = entry
      ? await api.put<Saved>(`/api/entries/${String(entry.id)}`, { ...body, version })
      : await api.post<Saved>('/api/entries', body);
    await queryClient.invalidateQueries({ queryKey: ['/api/entries'] });
    const notices = result.warnings ?? [];
    if (entry) {
      setVersion(result.version ?? version);
      if (notices.length === 0) { onClose(); return; }
      setWarnings(notices); // stay open: the notice must be read
      return;
    }
    writeLastUsed({ chamber: values.chamber_number, potatoTypeId: values.potato_type_id });
    f.reset({ ...EMPTY, date: todayIso(), potato_type_id: String(values.potato_type_id), chamber_number: numberToInput(values.chamber_number) });
    setSaved(true);
    setWarnings(notices);
  };

  const { form, submit, saving, failure, clearFailure } = useServerForm({
    schema: entrySchema,
    defaultValues: entry ? valuesOf(entry) : newValues(),
    onSubmit: async (values, f) => {
      try {
        await save(values, false, f);
      } catch (error) {
        const handled = reactToRefusal(error, {
          isAdmin,
          ask: (r) => { setAsking({ message: r.message, figures: r.figures, values }); },
          weightError: (message) => { f.setError('weight', { type: 'server', message }); },
        });
        if (!handled) throw error; // no figures (a clerk) or another error: the server's message is shown as it is
      }
    },
  });

  // «تم الحفظ» goes away as soon as the next record is touched.
  useEffect(() => {
    const sub = form.watch(() => { setSaved(false); setWarnings([]); });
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

  return (
    <>
    <FormShell
      opened onClose={onClose} title={entry ? 'تعديل دخول' : 'إضافة دخول'} onSubmit={submit} saving={saving} failure={failure}
      onReload={() => { void reload(); }} listPath="/entries"
      status={<>
        {saved && <Alert color="stock" icon={<IconCheck size={20} aria-hidden />} role="status" className="fs-status">تم الحفظ</Alert>}
        <StockWarnings warnings={warnings} />
      </>}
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
    {asking && (
      <StockOverrideDialog
        message={asking.message} available={asking.figures} requested={{ label: 'الوزن المراد حفظه', weight: asking.values.weight }}
        onConfirm={async () => { await save(asking.values, true, form); setAsking(null); }}
        onClose={() => { setAsking(null); }}
      />
    )}
    </>
  );
}
