import { Button, Container, Group, Text, Title } from '@mantine/core';
import { IconLogout } from '@tabler/icons-react';
import type { ReactNode } from 'react';
import { useAuth } from '../auth/AuthProvider';

/** The simple header for this slice. The role-aware menus replace it in the layout ticket. */
export function Shell({ title, children }: { title: string; children?: ReactNode }) {
  const { state, signOut } = useAuth();
  return (
    <>
      <Group component="header" justify="space-between" wrap="wrap" p="md" bg="white" style={{ borderBlockEnd: '1px solid var(--mantine-color-slate-2)' }}>
        <Text fw={700}>{state.status === 'signedIn' ? state.user.full_name : ''}</Text>
        <Button variant="default" leftSection={<IconLogout size={20} aria-hidden />} onClick={() => void signOut()}>
          تسجيل الخروج
        </Button>
      </Group>
      <Container component="main" size="xl" p="md">
        <Title order={1} size="h2" mb="md">{title}</Title>
        {children}
      </Container>
    </>
  );
}
