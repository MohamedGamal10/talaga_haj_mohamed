import { Alert, Button, Checkbox, Paper, PasswordInput, Stack, TextInput, Title } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';
import { useEffect, useState, type SyntheticEvent } from 'react';
import { Navigate, useSearchParams } from 'react-router';
import { ApiError, errorMessage } from '../api/errors';
import { formatNumber } from '../format';
import { safeNext } from './safeNext';
import { landingPath, useAuth } from './AuthProvider';

export function SignInPage() {
  const { state, signIn } = useAuth();
  const [params] = useSearchParams();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(0); // seconds left after a 429
  const [target, setTarget] = useState<string | null>(null); // the server-validated `next`

  useEffect(() => {
    if (wait <= 0) return;
    const timer = setTimeout(() => { setWait((w) => w - 1); }, 1000);
    return () => { clearTimeout(timer); };
  }, [wait]);

  if (state.status === 'signedIn') {
    if (state.user.must_change_password) return <Navigate to="/change-password" replace />;
    return <Navigate to={safeNext(target) ?? landingPath(state.user.role)} replace />;
  }

  const submit = async (event: SyntheticEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setTarget(await signIn({ username, password, rememberMe, next: safeNext(params.get('next')) ?? undefined }));
    } catch (e) {
      setError(errorMessage(e));
      if (e instanceof ApiError && e.status === 429) setWait(e.retryAfter ?? 60);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Stack align="center" justify="center" mih="100dvh" p="md">
      <Paper withBorder shadow="sm" p="lg" w="100%" maw={400}>
        <form onSubmit={(e) => void submit(e)}>
          <Stack>
            <Title order={1} size="h2">تسجيل الدخول</Title>
            {error && <Alert color="red" icon={<IconAlertCircle aria-hidden />} role="alert">{error}</Alert>}
            <TextInput label="اسم المستخدم" autoComplete="username" required value={username}
              onChange={(e) => { setUsername(e.currentTarget.value); }} />
            <PasswordInput label="كلمة المرور" autoComplete="current-password" required value={password}
              onChange={(e) => { setPassword(e.currentTarget.value); }} />
            <Checkbox label="تذكرني" checked={rememberMe} onChange={(e) => { setRememberMe(e.currentTarget.checked); }} />
            <Button type="submit" loading={busy} disabled={wait > 0} fullWidth>
              {wait > 0 ? `دخول (${formatNumber(wait)})` : 'دخول'}
            </Button>
          </Stack>
        </form>
      </Paper>
    </Stack>
  );
}
