import { Text, TextInput } from '@mantine/core';
import { Controller, type Control, type FieldErrors, type UseFormRegister } from 'react-hook-form';
import type { z } from 'zod';
import type { AddKind } from '../forms/AddFromForm';
import { AddFromFormSelect } from '../forms/AddFromForm';
import type { ReferenceItem } from '../forms/referenceOptions';
import type { exitSchema } from './exitSchema';

export type ExitInput = z.input<ReturnType<typeof exitSchema>>;
export type ExitOutput = z.output<ReturnType<typeof exitSchema>>;
type IdField = 'buyer_id' | 'seller_id' | 'potato_type_id';

/** A Buyer, Seller or Potato type dropdown of the Exit form (with «إضافة» from inside the form). */
export function ExitSelect({ control, errors, name, kind, label, items }: {
  control: Control<ExitInput, unknown, ExitOutput>; errors: FieldErrors<ExitInput>; name: IdField; kind: AddKind; label: string; items: ReferenceItem[];
}) {
  return (
    <Controller control={control} name={name} render={({ field }) => (
      <AddFromFormSelect kind={kind} label={label} withAsterisk items={items} value={field.value} onChange={field.onChange}
        onBlur={field.onBlur} error={errors[name]?.message} />
    )} />
  );
}

/** The price per kg with the live total under it. Staff only: a clerk's form never renders it, so no money reaches a clerk. */
export function PriceField({ register, errors, total }: { register: UseFormRegister<ExitInput>; errors: FieldErrors<ExitInput>; total: string | null }) {
  return (
    <div>
      <TextInput label="سعر الكيلو (جنيه)" withAsterisk inputMode="decimal" autoComplete="off" {...register('price_per_unit')} error={errors.price_per_unit?.message} />
      {total && <Text role="status" fw={600} mt="xs">الإجمالي: {total} جنيه</Text>}
    </div>
  );
}
