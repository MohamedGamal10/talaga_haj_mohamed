import { Alert, Anchor, Button, Group, Text } from '@mantine/core';
import { IconAlertCircle, IconRefresh } from '@tabler/icons-react';
import { Link } from 'react-router';
import type { SaveFailure } from './useServerForm';

export const NETWORK_SAVE_MESSAGE = 'تعذّر الاتصال. تأكد من القائمة أن العملية لم تُحفظ قبل إعادة المحاولة';

/** A refusal that belongs to no field: the server's own message, the stale-version reload, or the lost-connection warning. */
export function SaveFailureNotice({ failure, onReload, listPath }: { failure: SaveFailure; onReload?: () => void; listPath: string }) {
  const icon = <IconAlertCircle size={20} aria-hidden />;
  if (failure.kind === 'network') {
    return (
      <Alert color="amber" icon={icon} role="alert">
        <Text>{NETWORK_SAVE_MESSAGE}</Text>
        <Anchor component={Link} to={listPath} mt="xs" display="inline-block">الذهاب إلى القائمة</Anchor>
      </Alert>
    );
  }
  return (
    <Alert color={failure.kind === 'stale' ? 'amber' : 'red'} icon={icon} role="alert">
      <Text>{failure.message}</Text>
      {failure.kind === 'stale' && onReload && (
        <Group mt="xs"><Button variant="default" leftSection={<IconRefresh size={18} aria-hidden />} onClick={onReload}>إعادة التحميل</Button></Group>
      )}
    </Alert>
  );
}
