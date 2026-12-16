import { Alert, Button, Group, Modal, Stack, Text } from '@mantine/core';
import { IconAlertCircle, IconKey, IconPencil, IconPlayerPause, IconPlayerPlay, IconPlus } from '@tabler/icons-react';
import { useQueryClient } from '@tanstack/react-query';
import { lazy, Suspense, useState } from 'react';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { useApiQuery, type Page } from '../api/query';
import { ResponsiveTable, type Column } from '../components/ResponsiveTable';
import { RowMenu } from '../forms/RowMenu';
import { Pagination } from '../lists/Pagination';
import { PAGE_SIZE, useUrlList } from '../lists/useUrlList';
import { ROLE_LABEL } from './userSchema';
import type { User } from './UserForms';
import './users.css';

const UserForm = lazy(() => import('./UserForms').then((m) => ({ default: m.UserForm })));
const EditUserForm = lazy(() => import('./UserForms').then((m) => ({ default: m.EditUserForm })));
const ResetPasswordForm = lazy(() => import('./UserForms').then((m) => ({ default: m.ResetPasswordForm })));

type Dialog = { kind: 'form'; user?: User } | { kind: 'reset'; user: User } | null;

/** The Admin's users page. No delete here: a user with history is deactivated instead. */
export function UsersPage() {
  const { page, setPage } = useUrlList([]);
  const list = useApiQuery<Page<User>>('/api/users', { page, page_size: PAGE_SIZE });
  const queryClient = useQueryClient();
  const [dialog, setDialog] = useState<Dialog>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirming, setConfirming] = useState<User | null>(null);

  const toggle = async (user: User, action: 'deactivate' | 'reactivate') => {
    setNotice(null);
    try {
      await api.post(`/api/users/${String(user.id)}/${action}`, {});
      await queryClient.invalidateQueries({ queryKey: ['/api/users'] });
    } catch (e) {
      setNotice(errorMessage(e)); // the server's Arabic refusal (yourself, the last active Admin)
    }
  };

  const columns: Column<User>[] = [
    { key: 'name', header: 'الاسم', render: (u) => <>{u.full_name}{u.deactivated && <> <span className="user-chip">موقوف</span></>}</> },
    { key: 'username', header: 'اسم المستخدم', render: (u) => <span dir="ltr" className="user-username">{u.username}</span> },
    { key: 'role', header: 'الدور', render: (u) => ROLE_LABEL[u.role as keyof typeof ROLE_LABEL] },
  ];

  return (
    <Stack gap="md">
      <Group justify="flex-end">
        <Button leftSection={<IconPlus size={20} aria-hidden />} onClick={() => { setDialog({ kind: 'form' }); }}>إضافة مستخدم</Button>
      </Group>
      {notice && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert" withCloseButton closeButtonLabel="إغلاق" onClose={() => { setNotice(null); }}>{notice}</Alert>}
      {list.isError && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert">{errorMessage(list.error)}</Alert>}
      <ResponsiveTable
        label="المستخدمون"
        columns={columns}
        rows={list.data?.items ?? []}
        rowKey={(u) => u.id}
        loading={list.isPending}
        empty={{ text: 'لا يوجد مستخدمون' }}
        rowActions={(u) => (
          <RowMenu label="خيارات" items={[
            { label: 'تعديل', icon: <IconPencil size={18} aria-hidden />, onClick: () => { setDialog({ kind: 'form', user: u }); } },
            { label: 'إعادة تعيين كلمة المرور', icon: <IconKey size={18} aria-hidden />, onClick: () => { setDialog({ kind: 'reset', user: u }); } },
            u.deactivated
              ? { label: 'إعادة التفعيل', icon: <IconPlayerPlay size={18} aria-hidden />, onClick: () => { void toggle(u, 'reactivate'); } }
              : { label: 'إيقاف', icon: <IconPlayerPause size={18} aria-hidden />, danger: true, onClick: () => { setConfirming(u); } },
          ]} />
        )}
      />
      {list.data && list.data.total > 0 && <Pagination page={page} total={list.data.total} pageSize={PAGE_SIZE} onPage={setPage} />}
      {dialog?.kind === 'form' && (
        <Suspense fallback={null}>
          {dialog.user ? <EditUserForm key={dialog.user.id} user={dialog.user} onClose={() => { setDialog(null); }} /> : <UserForm onClose={() => { setDialog(null); }} />}
        </Suspense>
      )}
      {dialog?.kind === 'reset' && (
        <Suspense fallback={null}><ResetPasswordForm key={dialog.user.id} user={dialog.user} onClose={() => { setDialog(null); }} /></Suspense>
      )}
      {confirming && (
        <Modal opened onClose={() => { setConfirming(null); }} title="إيقاف مستخدم" centered closeButtonProps={{ size: 44 }}>
          <Text>{`هل تريد إيقاف ${confirming.full_name}؟ سيُسجَّل خروجه من كل الأجهزة ولن يستطيع الدخول حتى تعيد تفعيله.`}</Text>
          <Group mt="lg" grow>
            <Button variant="default" data-autofocus onClick={() => { setConfirming(null); }}>إلغاء</Button>
            <Button color="red" onClick={() => { const u = confirming; setConfirming(null); void toggle(u, 'deactivate'); }}>إيقاف</Button>
          </Group>
        </Modal>
      )}
    </Stack>
  );
}
