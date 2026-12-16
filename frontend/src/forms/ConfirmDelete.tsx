import { Alert, Button, Group, Modal, Text } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';
import { useRef, useState } from 'react';
import { errorMessage } from '../api/errors';

/**
 * «حذف» confirmation. The cancel button has the focus, so a stray Enter or tap cannot delete.
 * `onConfirm` does the DELETE and throws on failure; the server's message is shown here and the dialog stays open.
 */
export function ConfirmDelete({ title, question, onConfirm, onClose }: { title: string; question: string; onConfirm: () => Promise<void>; onClose: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inFlight = useRef(false);

  const confirm = async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError(null);
    try {
      await onConfirm();
      onClose();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };

  return (
    <Modal opened onClose={onClose} title={title} centered closeButtonProps={{ size: 44 }} closeOnEscape={!busy} closeOnClickOutside={!busy}>
      <Text>{question}</Text>
      {error && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert" mt="md">{error}</Alert>}
      <Group mt="lg" grow>
        <Button variant="default" data-autofocus onClick={onClose}>إلغاء</Button>
        <Button color="red" loading={busy} onClick={() => { void confirm(); }}>حذف</Button>
      </Group>
    </Modal>
  );
}
