import { Alert, Button, Container, Group, Paper, PasswordInput, Stack, Title } from '@mantine/core';
import { IconAlertCircle, IconCheck } from '@tabler/icons-react';
import { useState, type SyntheticEvent } from 'react';
import { useNavigate } from 'react-router';
import { api } from '../api/client';
import { errorMessage } from '../api/errors';
import { landingPath, useAuth, type User } from './AuthProvider';

/**
 * Forced after a new user or an Admin reset (no cancel, then the landing page), and self-service
 * otherwise. The server ends this user's other devices' Sessions on success.
 */
export function ChangePasswordPage() {
  const { state, setUser } = useAuth();
  const navigate = useNavigate();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  if (state.status !== 'signedIn') return null;
  const forced = state.user.must_change_password;

  const submit = async (event: SyntheticEvent) => {
    event.preventDefault();
    setDone(false);
    if (next !== confirm) {
      setError('تأكيد كلمة المرور غير مطابق');
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const user = await api.post<User>('/api/auth/change-password', { current_password: current, new_password: next });
      setUser(user);
      if (forced) void navigate(landingPath(user.role), { replace: true });
      else {
        setDone(true);
        setCurrent('');
        setNext('');
        setConfirm('');
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Container size="xs" p="md" component="main">
      <Paper withBorder shadow="sm" p="lg">
        <form onSubmit={(e) => void submit(e)}>
          <Stack>
            <Title order={1} size="h2">تغيير كلمة المرور</Title>
            {forced && <Alert color="yellow" role="note">يجب تغيير كلمة المرور قبل المتابعة</Alert>}
            {error && <Alert color="red" icon={<IconAlertCircle aria-hidden />} role="alert">{error}</Alert>}
            {done && <Alert color="green" icon={<IconCheck aria-hidden />} role="status">تم تغيير كلمة المرور</Alert>}
            <PasswordInput label="كلمة المرور الحالية" autoComplete="current-password" required value={current}
              onChange={(e) => { setCurrent(e.currentTarget.value); }} />
            <PasswordInput label="كلمة المرور الجديدة" autoComplete="new-password" required value={next}
              onChange={(e) => { setNext(e.currentTarget.value); }} />
            <PasswordInput label="تأكيد كلمة المرور الجديدة" autoComplete="new-password" required value={confirm}
              onChange={(e) => { setConfirm(e.currentTarget.value); }} />
            <Group>
              <Button type="submit" loading={busy}>حفظ</Button>
              {!forced && <Button variant="default" onClick={() => { void navigate(-1); }}>إلغاء</Button>}
            </Group>
          </Stack>
        </form>
      </Paper>
    </Container>
  );
}
