import { Alert } from '@mantine/core';
import { IconAlertTriangle } from '@tabler/icons-react';

/** The server's warnings after a successful save (e.g. more sacks than in Stock): a yellow notice, the save already happened. */
export function StockWarnings({ warnings }: { warnings: readonly string[] }) {
  if (warnings.length === 0) return null;
  return (
    <Alert color="amber" icon={<IconAlertTriangle size={20} aria-hidden />} role="status" className="fs-status">
      {warnings.map((w) => <div key={w}>{w}</div>)}
    </Alert>
  );
}
