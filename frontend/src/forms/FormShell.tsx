import { Button, Drawer, Loader, Modal, Stack } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import type { BaseSyntheticEvent, ReactNode } from 'react';
import type { SaveFailure } from './useServerForm';
import { SaveFailureNotice } from './SaveFailureNotice';
import './form.css';

/** 44 px close button (Mantine's default is 28). */
export const CLOSE = { size: 44 } as const;

export interface FormShellProps {
  opened: boolean;
  onClose: () => void;
  title: string;
  /** The form's onSubmit (from useServerForm). */
  onSubmit: (event?: BaseSyntheticEvent) => Promise<void>;
  saving: boolean;
  failure: SaveFailure | null;
  /** «إعادة التحميل» on a stale save: load the record again into the form. */
  onReload?: () => void;
  /** Where the network-failure message sends the user to check whether the save went through. */
  listPath: string;
  /** «تم الحفظ» etc.: shown at the top, above the fields. */
  status?: ReactNode;
  submitLabel?: string;
  children: ReactNode;
}

/**
 * The one form container. Phone (< 768 px): full screen, «حفظ» fixed at the bottom above the safe area.
 * Tablet and laptop: a drawer from the right (the start side), «حفظ» at the foot of it.
 * The save button shows a spinner and is disabled while saving; the form stays filled after any failure.
 */
export function FormShell({ opened, onClose, title, onSubmit, saving, failure, onReload, listPath, status, submitLabel = 'حفظ', children }: FormShellProps) {
  const wide = useMediaQuery('(min-width: 48em)', false, { getInitialValueInEffect: false });
  const body = (
    <form onSubmit={(e) => { void onSubmit(e); }} noValidate className="fs-form">
      <Stack gap="md" className="fs-fields">
        {status}
        {failure && <SaveFailureNotice failure={failure} onReload={onReload} listPath={listPath} />}
        {children}
      </Stack>
      <div className="fs-footer">
        <Button type="submit" fullWidth disabled={saving} leftSection={saving ? <Loader size={16} color="white" aria-hidden /> : undefined}>{submitLabel}</Button>
      </div>
    </form>
  );
  if (wide) {
    return <Drawer opened={opened} onClose={onClose} position="left" size="md" title={title} closeButtonProps={CLOSE} closeOnClickOutside={!saving} closeOnEscape={!saving}>{body}</Drawer>;
  }
  return <Modal opened={opened} onClose={onClose} fullScreen title={title} closeButtonProps={CLOSE} closeOnEscape={!saving}>{body}</Modal>;
}
