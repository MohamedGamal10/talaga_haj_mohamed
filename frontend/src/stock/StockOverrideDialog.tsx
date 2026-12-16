import { Alert, Button, Group, Modal } from '@mantine/core';
import { IconAlertCircle, IconAlertTriangle } from '@tabler/icons-react';
import { useRef, useState } from 'react';
import { errorMessage } from '../api/errors';
import { formatNumber } from '../format';
import { CLOSE } from '../forms/FormShell';
import type { StockFigures } from './stockOverride';
import './stock.css';

export interface StockOverrideDialogProps {
  /** The server's Arabic message for the refusal. */
  message: string;
  available: StockFigures;
  /** The weight this save (or delete) would take out of Stock, and what to call it. */
  requested: { label: string; weight: number };
  /** Sends the same request again with `override_stock: true`; throws on failure (the message stays in the dialog). */
  onConfirm: () => Promise<void>;
  onClose: () => void;
}

/**
 * The Admin's Stock override confirmation (violet, MASTER.md): the figures in Stock against the weight being saved,
 * and a button named for the action. Cancel has the focus, so a stray Enter cannot override.
 */
export function StockOverrideDialog({ message, available, requested, onConfirm, onClose }: StockOverrideDialogProps) {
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
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  };

  return (
    <Modal opened onClose={onClose} title="تجاوز المخزون" centered closeButtonProps={CLOSE} closeOnEscape={!busy} closeOnClickOutside={!busy}>
      <div className="so-notice" role="alert">
        <IconAlertTriangle size={24} aria-hidden />
        <p>{message}</p>
      </div>
      <dl className="so-figures">
        <div><dt>الوزن المتاح</dt><dd>{formatNumber(available.weight)} كجم</dd></div>
        <div><dt>الأكياس المتاحة</dt><dd>{formatNumber(available.sacks)}</dd></div>
        <div><dt>{requested.label}</dt><dd>{formatNumber(requested.weight)} كجم</dd></div>
      </dl>
      {error && <Alert color="red" icon={<IconAlertCircle size={20} aria-hidden />} role="alert" mt="md">{error}</Alert>}
      <Group mt="lg" grow>
        <Button variant="default" data-autofocus onClick={onClose}>إلغاء</Button>
        <Button color="violet" loading={busy} onClick={() => { void confirm(); }}>حفظ مع تجاوز المخزون</Button>
      </Group>
    </Modal>
  );
}
