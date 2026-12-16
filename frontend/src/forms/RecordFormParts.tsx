import { Alert } from '@mantine/core';
import { IconCheck } from '@tabler/icons-react';
import { StockOverrideDialog } from '../stock/StockOverrideDialog';
import { StockWarnings } from '../stock/StockWarnings';
import type { StockFigures } from '../stock/stockOverride';

/** «تم الحفظ» and the sacks warning, shown above the fields of an Entry or Exit form. */
export function SaveStatus({ saved, warnings }: { saved: boolean; warnings: string[] }) {
  return (
    <>
      {saved && <Alert color="stock" icon={<IconCheck size={20} aria-hidden />} role="status" className="fs-status">تم الحفظ</Alert>}
      <StockWarnings warnings={warnings} />
    </>
  );
}

/** The Admin's «override Stock» dialog for a save the server refused for stock. */
export function SaveOverrideDialog({ asking, onConfirm, onClose }: {
  asking: { message: string; figures: StockFigures; values: { weight: number } } | null; onConfirm: () => Promise<void>; onClose: () => void;
}) {
  if (!asking) return null;
  return (
    <StockOverrideDialog
      message={asking.message} available={asking.figures} requested={{ label: 'الوزن المراد حفظه', weight: asking.values.weight }}
      onConfirm={onConfirm} onClose={onClose}
    />
  );
}
