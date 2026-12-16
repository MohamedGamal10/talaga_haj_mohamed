import { Button, Group, Modal, Stack, Text, TextInput } from '@mantine/core';
import { useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { z } from 'zod';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { toArabicDigits } from '../format';
import { CLOSE, FormShell } from '../forms/FormShell';
import { optionalText } from '../forms/fields';
import { useServerForm } from '../forms/useServerForm';
import type { Kind, Row } from './kinds';

const schema = z.object({
  name: z.string().trim().min(1, 'الاسم مطلوب'),
  phone: optionalText,
});

interface Match { id: number; name: string; phone?: string | null }

/**
 * Add (no `row`) or rename/edit a Seller, Buyer or Potato type. Mount it while open.
 * A Seller/Buyer whose name exists is asked about first (name-check, same question as in the forms); a Potato type with an
 * existing name is refused by the server (409) and its message shows in the form.
 */
export function BasicForm({ kind, row, onClose }: { kind: Kind; row?: Row; onClose: () => void }) {
  const queryClient = useQueryClient();
  const [confirm, setConfirm] = useState<{ values: z.output<typeof schema>; matches: Match[] } | null>(null);
  const [checking, setChecking] = useState(false);

  const send = async (values: z.output<typeof schema>) => {
    const body = kind.hasPhone ? { name: values.name, phone: values.phone } : { name: values.name };
    if (row) await api.put(`${kind.path}/${String(row.id)}`, body);
    else await api.post(kind.path, body);
    await queryClient.invalidateQueries({ queryKey: [kind.path] });
    onClose();
  };

  const { form, submit, saving, failure } = useServerForm({
    schema,
    defaultValues: { name: row?.name ?? '', phone: row?.phone ?? '' },
    onSubmit: async (values) => {
      if (kind.ask !== null) {
        setChecking(true);
        try {
          const check = await api.get<{ duplicate: boolean; matches: Match[] }>(`${kind.path}/name-check`, { query: { name: values.name, exclude_id: row?.id } });
          if (check.duplicate) { setConfirm({ values, matches: check.matches }); return; }
        } finally { setChecking(false); }
      }
      await send(values);
    },
  });

  const [problem, setProblem] = useState<string | null>(null);
  const confirmed = async () => {
    if (!confirm) return;
    try { await send(confirm.values); } catch (e) { setProblem(errorMessage(e)); setConfirm(null); }
  };

  const { errors } = form.formState;
  return (
    <>
      <FormShell opened onClose={onClose} title={row ? kind.editTitle : kind.addTitle} onSubmit={submit} saving={saving || checking}
        failure={failure ?? (problem ? { kind: 'error', message: problem } : null)} listPath="/basic-data">
        <Stack gap="md">
          <TextInput label="الاسم" withAsterisk autoComplete="off" data-autofocus {...form.register('name')} error={errors.name?.message} />
          {kind.hasPhone && (
            <TextInput label="رقم الهاتف" type="tel" inputMode="tel" autoComplete="off" {...form.register('phone')} error={errors.phone?.message} />
          )}
        </Stack>
      </FormShell>
      <Modal opened={confirm !== null} onClose={() => { setConfirm(null); }} title="تنبيه" zIndex={1000} closeButtonProps={CLOSE} centered>
        <Stack gap="md">
          <Text role="alert">{kind.ask}</Text>
          {confirm?.matches.map((m) => (
            <Text key={m.id} size="sm" c="dimmed">{m.name}{m.phone ? ` - ${toArabicDigits(m.phone)}` : ''}</Text>
          ))}
          <Group grow>
            <Button variant="default" onClick={() => { setConfirm(null); }}>لا</Button>
            <Button onClick={() => { void confirmed(); }}>نعم</Button>
          </Group>
        </Stack>
      </Modal>
    </>
  );
}
