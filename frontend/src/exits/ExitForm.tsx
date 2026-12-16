import { Alert, SimpleGrid, Stack, Textarea, TextInput } from '@mantine/core';
import { useMemo } from 'react';
import { Controller } from 'react-hook-form';
import { useReference } from '../api/query';
import { useRole } from '../auth/AuthProvider';
import { numberToInput } from '../format';
import { DateField } from '../forms/DateField';
import { FormShell } from '../forms/FormShell';
import { SaveOverrideDialog, SaveStatus } from '../forms/RecordFormParts';
import { useRecordForm } from '../forms/useRecordForm';
import { ExitSelect, PriceField, type ExitInput } from './ExitFormParts';
import { exitSchema } from './exitSchema';
import { liveTotal } from './liveTotal';
import type { Exit } from './exitTypes';

const EMPTY: ExitInput = { buyer_id: '', seller_id: '', potato_type_id: '', chamber_number: '', weight: '', sacks_count: '', price_per_unit: '', date: '', notes: '' };

function valuesOf(exit: Exit): ExitInput {
  return {
    buyer_id: String(exit.buyer_id), seller_id: String(exit.seller_id), potato_type_id: String(exit.potato_type_id),
    chamber_number: numberToInput(exit.chamber_number), weight: numberToInput(exit.weight), sacks_count: numberToInput(exit.sacks_count),
    price_per_unit: exit.price_per_unit == null ? '' : numberToInput(Number(exit.price_per_unit)), date: exit.date, notes: exit.notes ?? '',
  };
}

export { liveTotal };

/**
 * Add (no `exit`) or edit an Exit. Mount it while it is open (same approach as EntryForm).
 * Staff get a required price per kg with the live total under it; a clerk's form has no price and no money or stock anywhere.
 * An Exit over Stock is refused by the server (409): the Admin gets the override dialog, the Accountant the figures under the weight,
 * a clerk only the server's message (the server sends a clerk no figures). The sacks-over-Stock warning shows after the save.
 */
export function ExitForm({ exit, onClose }: { exit?: Exit; onClose: () => void }) {
  const { isStaff: staff } = useRole();
  const schema = useMemo(() => exitSchema(staff), [staff]);
  const buyers = useReference('/api/buyers');
  const sellers = useReference('/api/sellers');
  const types = useReference('/api/potato-types');
  const { form, submit, saving, failure, saved, warnings, reload, asking, confirmOverride, dismissOverride } = useRecordForm({
    schema, record: exit, endpoint: '/api/exits', invalidate: ['/api/exits', '/api/review-queue'], empty: EMPTY, valuesOf, onClose,
  });

  const [weight, price] = form.watch(['weight', 'price_per_unit']);
  const total = staff ? liveTotal(weight, price ?? '') : null;
  const { errors } = form.formState;
  const selectProps = { control: form.control, errors };

  return (
    <>
    <FormShell
      opened onClose={onClose} title={exit ? 'تعديل خروج' : 'إضافة خروج'} onSubmit={submit} saving={saving} failure={failure}
      onReload={() => { void reload(); }} listPath="/exits"
      status={<SaveStatus saved={saved} warnings={warnings} />}
    >
      <Stack gap="md">
        <ExitSelect {...selectProps} name="buyer_id" kind="buyer" label="المشتري" items={buyers.items} />
        <ExitSelect {...selectProps} name="seller_id" kind="seller" label="البائع" items={sellers.items} />
        <SimpleGrid cols={{ base: 1, sm: 2 }} spacing="md">
          <ExitSelect {...selectProps} name="potato_type_id" kind="potato_type" label="النوع" items={types.items} />
          <TextInput label="العنبر" withAsterisk inputMode="numeric" autoComplete="off" {...form.register('chamber_number')} error={errors.chamber_number?.message} />
          <TextInput label="الوزن (كجم)" withAsterisk inputMode="decimal" autoComplete="off" {...form.register('weight')} error={errors.weight?.message} />
          <TextInput label="الأكياس (عدد)" withAsterisk inputMode="numeric" autoComplete="off" {...form.register('sacks_count')} error={errors.sacks_count?.message} />
          <Controller control={form.control} name="date" render={({ field }) => (
            <DateField label="التاريخ" withAsterisk value={field.value || null} onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={errors.date?.message} />
          )} />
        </SimpleGrid>
        {staff && <PriceField register={form.register} errors={errors} total={total} />}
        <Textarea label="ملاحظات" size="md" autosize minRows={2} {...form.register('notes')} error={errors.notes?.message} />
        {errors.root?.message && <Alert color="red" role="alert">{errors.root.message}</Alert>}
      </Stack>
    </FormShell>
    <SaveOverrideDialog asking={asking} onConfirm={confirmOverride} onClose={dismissOverride} />
    </>
  );
}
