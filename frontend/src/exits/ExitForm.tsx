import { Alert, SimpleGrid, Stack, Text, Textarea, TextInput } from '@mantine/core';
import { IconCheck } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState } from 'react';
import { Controller, type UseFormReturn } from 'react-hook-form';
import type { z } from 'zod';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useReference } from '../api/query';
import { useAuth } from '../auth/AuthProvider';
import { readLastUsed, writeLastUsed } from '../entries/lastUsed';
import { formatMoney, numberToInput, parseNumber } from '../format';
import { AddFromFormSelect } from '../forms/AddFromForm';
import { DateField } from '../forms/DateField';
import { todayIso } from '../forms/fields';
import { FormShell } from '../forms/FormShell';
import { useServerForm } from '../forms/useServerForm';
import { StockOverrideDialog } from '../stock/StockOverrideDialog';
import { StockWarnings } from '../stock/StockWarnings';
import { reactToRefusal, type StockFigures } from '../stock/stockOverride';
import { exitSchema } from './exitSchema';
import type { Exit } from './exitTypes';

type Values = z.input<ReturnType<typeof exitSchema>>;
type Output = z.output<ReturnType<typeof exitSchema>>;
/** What the server answers to a save: `warnings` (e.g. sacks over Stock) and the new `version`. */
interface Saved { version?: number; warnings?: string[] }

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
 * An Exit over Stock is refused by the server (409): the Admin gets the override dialog, the Accountant the figures under the weight,
 * a clerk only the server's message (the server sends a clerk no figures). The sacks-over-Stock warning shows after the save.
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
  const [warnings, setWarnings] = useState<string[]>([]);
  const [asking, setAsking] = useState<{ message: string; figures: StockFigures; values: Output } | null>(null);
  const isAdmin = state.status === 'signedIn' && state.user.role === 'admin';

  /** Sends the Exit (the same request again with `override_stock` after the Admin confirmed). Throws on failure. */
  const save = async (values: Output, override: boolean, f: UseFormReturn<Values, unknown, Output>) => {
    const body = override ? { ...values, override_stock: true } : values;
    const result = exit
      ? await api.put<Saved>(`/api/exits/${String(exit.id)}`, { ...body, version })
      : await api.post<Saved>('/api/exits', body);
    await queryClient.invalidateQueries({ queryKey: ['/api/exits'] });
    await queryClient.invalidateQueries({ queryKey: ['/api/review-queue'] });
    const notices = result.warnings ?? [];
    if (exit) {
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
    schema,
    defaultValues: exit ? valuesOf(exit) : newValues(),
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
  const select = (name: 'buyer_id' | 'seller_id' | 'potato_type_id', kind: 'buyer' | 'seller' | 'potato_type', label: string, items: { id: number; name: string }[]) => (
    <Controller control={form.control} name={name} render={({ field }) => (
      <AddFromFormSelect kind={kind} label={label} withAsterisk items={items} value={field.value} onChange={field.onChange}
        onBlur={field.onBlur} error={errors[name]?.message} />
    )} />
  );

  return (
    <>
    <FormShell
      opened onClose={onClose} title={exit ? 'تعديل خروج' : 'إضافة خروج'} onSubmit={submit} saving={saving} failure={failure}
      onReload={() => { void reload(); }} listPath="/exits"
      status={<>
        {saved && <Alert color="stock" icon={<IconCheck size={20} aria-hidden />} role="status" className="fs-status">تم الحفظ</Alert>}
        <StockWarnings warnings={warnings} />
      </>}
    >
      <Stack gap="md">
        {select('buyer_id', 'buyer', 'المشتري', buyers.items)}
        {select('seller_id', 'seller', 'البائع', sellers.items)}
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
          {select('potato_type_id', 'potato_type', 'النوع', types.items)}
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
