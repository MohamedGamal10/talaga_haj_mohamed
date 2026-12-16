import { Alert, Select, SimpleGrid, Stack, Text, Textarea, TextInput } from '@mantine/core';
import { IconCheck } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { Controller } from 'react-hook-form';
import type { z } from 'zod';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useReference } from '../api/query';
import { useAuth } from '../auth/AuthProvider';
import { readLastUsed, writeLastUsed } from '../entries/lastUsed';
import { formatMoney, numberToInput, parseNumber } from '../format';
import { DateField } from '../forms/DateField';
import { todayIso } from '../forms/fields';
import { FormShell } from '../forms/FormShell';
import { useServerForm } from '../forms/useServerForm';
import { exitSchema } from './exitSchema';
import type { Exit } from './exitTypes';

type Values = z.input<ReturnType<typeof exitSchema>>;

const EMPTY: Values = { buyer_id: '', seller_id: '', potato_type_id: '', chamber_number: '', weight: '', sacks_count: '', price_per_unit: '', date: '', notes: '' };

function valuesOf(exit: Exit): Values {
  return {
    buyer_id: String(exit.buyer_id), seller_id: String(exit.seller_id), potato_type_id: String(exit.potato_type_id),
    chamber_number: numberToInput(exit.chamber_number), weight: numberToInput(exit.weight), sacks_count: numberToInput(exit.sacks_count),
    price_per_unit: exit.price_per_unit == null ? '' : numberToInput(Number(exit.price_per_unit)), date: exit.date, notes: exit.notes ?? '',
  };
}

/** A new record starts with today and the last Chamber and Potato type used on this device (Buyer and Seller are never guessed). */
function newValues(): Values {
  const last = readLastUsed();
  return { ...EMPTY, date: todayIso(), potato_type_id: last ? String(last.potatoTypeId) : '', chamber_number: last ? numberToInput(last.chamber) : '' };
}

/** weight × price per kg, rounded half-up to 2 places (display only: the server computes the real total). */
export function liveTotal(weight: string, price: string): string | null {
  const w = parseNumber(weight);
  const p = parseNumber(price);
  if (!(w > 0) || !(p > 0)) return null;
  return formatMoney(Math.round(w * p * 100 + 1e-9) / 100);
}

/**
 * Add (no `exit`) or edit an Exit. Mount it while it is open (same approach as EntryForm).
 * Staff get a required price per kg with the live total under it; a clerk's form has no price and no money or stock anywhere.
 * An Exit over Stock is refused by the server: its Arabic message is shown as it is (the override dialog is ticket #46).
 */
export function ExitForm({ exit, onClose }: { exit?: Exit; onClose: () => void }) {
  const { state } = useAuth();
  const staff = state.status === 'signedIn' && state.user.role !== 'clerk';
  const schema = useMemo(() => exitSchema(staff), [staff]);
  const queryClient = useQueryClient();
  const buyers = useReference('/api/buyers');
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const [version, setVersion] = useState(exit?.version ?? 0);
  const [saved, setSaved] = useState(false);

  const { form, submit, saving, failure, clearFailure } = useServerForm({
    schema,
    defaultValues: exit ? valuesOf(exit) : newValues(),
    onSubmit: async (values, f) => {
      if (exit) {
        await api.put(`/api/exits/${String(exit.id)}`, { ...values, version });
        await queryClient.invalidateQueries({ queryKey: ['/api/exits'] });
        await queryClient.invalidateQueries({ queryKey: ['/api/review-queue'] });
        onClose();
        return;
      }
      await api.post('/api/exits', values);
      writeLastUsed({ chamber: values.chamber_number, potatoTypeId: values.potato_type_id });
      await queryClient.invalidateQueries({ queryKey: ['/api/exits'] });
      await queryClient.invalidateQueries({ queryKey: ['/api/review-queue'] });
      f.reset({ ...EMPTY, date: todayIso(), potato_type_id: String(values.potato_type_id), chamber_number: numberToInput(values.chamber_number) });
      setSaved(true);
    },
  });

  // «تم الحفظ» goes away as soon as the next record is touched.
  useEffect(() => {
    const sub = form.watch(() => { setSaved(false); });
    return () => { sub.unsubscribe(); };
  }, [form]);

  const [weight, price] = form.watch(['weight', 'price_per_unit']);
  const total = staff ? liveTotal(weight, price ?? '') : null;

  const reload = async () => {
    if (!exit) return;
    try {
      const fresh = await api.get<Exit>(`/api/exits/${String(exit.id)}`);
      form.reset(valuesOf(fresh));
      setVersion(fresh.version);
      clearFailure();
    } catch (error) {
      form.setError('root', { message: errorMessage(error) });
    }
  };

  const { errors } = form.formState;
  const options = (items: { id: number; name: string }[]) => items.map((i) => ({ value: String(i.id), label: i.name }));
  const select = (name: 'buyer_id' | 'seller_id' | 'potato_type_id', label: string, items: { id: number; name: string }[]) => (
    <Controller control={form.control} name={name} render={({ field }) => (
      <Select label={label} withAsterisk data={options(items)} nothingFoundMessage="لا توجد نتائج" value={field.value || null}
        onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={errors[name]?.message} />
    )} />
  );

  return (
    <FormShell
      opened onClose={onClose} title={exit ? 'تعديل خروج' : 'إضافة خروج'} onSubmit={submit} saving={saving} failure={failure}
      onReload={() => { void reload(); }} listPath="/exits"
      status={saved && <Alert color="stock" icon={<IconCheck size={20} aria-hidden />} role="status" className="fs-status">تم الحفظ</Alert>}
    >
      <Stack gap="md">
        {select('buyer_id', 'المشتري', buyers.items)}
        {select('seller_id', 'البائع', sellers.items)}
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
          {select('potato_type_id', 'النوع', types.items)}
          <TextInput label="العنبر" withAsterisk inputMode="numeric" autoComplete="off" {...form.register('chamber_number')} error={errors.chamber_number?.message} />
          <TextInput label="الوزن (كجم)" withAsterisk inputMode="decimal" autoComplete="off" {...form.register('weight')} error={errors.weight?.message} />
          <TextInput label="الأكياس (عدد)" withAsterisk inputMode="numeric" autoComplete="off" {...form.register('sacks_count')} error={errors.sacks_count?.message} />
          <Controller control={form.control} name="date" render={({ field }) => (
            <DateField label="التاريخ" withAsterisk value={field.value || null} onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={errors.date?.message} />
          )} />
        </SimpleGrid>
        {staff && (
          <div>
            <TextInput label="سعر الكيلو (جنيه)" withAsterisk inputMode="decimal" autoComplete="off" {...form.register('price_per_unit')} error={errors.price_per_unit?.message} />
            {total && <Text role="status" fw={600} mt="xs">الإجمالي: {total} جنيه</Text>}
          </div>
        )}
        <Textarea label="ملاحظات" size="md" autosize minRows={2} {...form.register('notes')} error={errors.notes?.message} />
        {errors.root?.message && <Alert color="red" role="alert">{errors.root.message}</Alert>}
      </Stack>
    </FormShell>
  );
}
