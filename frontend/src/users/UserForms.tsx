import { Select, Stack, TextInput } from '@mantine/core';
import { useQueryClient } from '@tanstack/react-query';
import { Controller, type Control } from 'react-hook-form';
import { api } from '../api/client';
import type { components } from '../api/schema';
import { FormShell } from '../forms/FormShell';
import { useServerForm } from '../forms/useServerForm';
import { resetSchema, ROLE_LABEL, ROLES, userCreateSchema, userEditSchema } from './userSchema';

export type User = components['schemas']['app__routers__users__UserOut'];
const ROLE_OPTIONS = ROLES.map((r) => ({ value: r, label: ROLE_LABEL[r] }));

function RoleSelect({ control, error }: { control: Control<{ role: string }>; error?: string }) {
  return (
    <Controller control={control} name="role" render={({ field }) => (
      <Select label="الدور" withAsterisk data={ROLE_OPTIONS} allowDeselect={false} value={field.value || null}
        onChange={(v) => { field.onChange(v ?? ''); }} onBlur={field.onBlur} error={error} />
    )} />
  );
}

/** Add a user: name, username, role and a temporary password the Admin types. Mount while open. */
export function UserForm({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const { form, submit, saving, failure } = useServerForm({
    schema: userCreateSchema,
    defaultValues: { full_name: '', username: '', role: '' as 'admin', password: '' },
    onSubmit: async (values) => {
      await api.post('/api/users', values);
      await queryClient.invalidateQueries({ queryKey: ['/api/users'] });
      onClose();
    },
  });
  const { errors } = form.formState;
  return (
    <FormShell opened onClose={onClose} title="إضافة مستخدم" onSubmit={submit} saving={saving} failure={failure} listPath="/users">
      <Stack gap="md">
        <TextInput label="الاسم" withAsterisk autoComplete="off" {...form.register('full_name')} error={errors.full_name?.message} />
        <TextInput label="اسم المستخدم" withAsterisk autoComplete="off" dir="ltr" {...form.register('username')} error={errors.username?.message} />
        <RoleSelect control={form.control as unknown as Control<{ role: string }>} error={errors.role?.message} />
        <TextInput label="كلمة مرور مؤقتة" description="سيُطلب من المستخدم تغييرها عند أول دخول" withAsterisk autoComplete="off" dir="ltr"
          {...form.register('password')} error={errors.password?.message} />
      </Stack>
    </FormShell>
  );
}

/** Edit name and role (the username stays as it is). Mount while open. */
export function EditUserForm({ user, onClose }: { user: User; onClose: () => void }) {
  const queryClient = useQueryClient();
  const { form, submit, saving, failure } = useServerForm({
    schema: userEditSchema,
    defaultValues: { full_name: user.full_name, role: user.role as 'admin' },
    onSubmit: async (values) => {
      await api.put(`/api/users/${String(user.id)}`, { ...values, username: user.username });
      await queryClient.invalidateQueries({ queryKey: ['/api/users'] });
      onClose();
    },
  });
  const { errors } = form.formState;
  return (
    <FormShell opened onClose={onClose} title="تعديل مستخدم" onSubmit={submit} saving={saving} failure={failure} listPath="/users">
      <Stack gap="md">
        <TextInput label="الاسم" withAsterisk autoComplete="off" {...form.register('full_name')} error={errors.full_name?.message} />
        <RoleSelect control={form.control as unknown as Control<{ role: string }>} error={errors.role?.message} />
      </Stack>
    </FormShell>
  );
}

/** Reset: the Admin types a temporary password; the user must change it at the next sign-in and is signed out everywhere. */
export function ResetPasswordForm({ user, onClose }: { user: User; onClose: () => void }) {
  const { form, submit, saving, failure } = useServerForm({
    schema: resetSchema,
    defaultValues: { new_password: '' },
    onSubmit: async (values) => {
      await api.post(`/api/users/${String(user.id)}/reset-password`, values);
      onClose();
    },
  });
  return (
    <FormShell opened onClose={onClose} title={`إعادة تعيين كلمة المرور: ${user.full_name}`} onSubmit={submit} saving={saving} failure={failure} listPath="/users">
      <TextInput label="كلمة مرور مؤقتة" description="سيُطلب من المستخدم تغييرها عند أول دخول، وسيُسجَّل خروجه من كل الأجهزة"
        withAsterisk autoComplete="off" dir="ltr" {...form.register('new_password')} error={form.formState.errors.new_password?.message} />
    </FormShell>
  );
}
