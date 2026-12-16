import { ActionIcon, Menu } from '@mantine/core';
import { IconDotsVertical } from '@tabler/icons-react';
import type { ReactNode } from 'react';

export interface RowMenuItem { label: string; icon: ReactNode; onClick: () => void; danger?: boolean }

/** The ⋮ menu of a row. Pass only the actions the role may take: with none, nothing is drawn (no greyed-out menus). */
export function RowMenu({ label, items }: { label: string; items: RowMenuItem[] }) {
  if (items.length === 0) return null;
  return (
    <Menu position="bottom-end" withinPortal>
      <Menu.Target>
        <ActionIcon variant="subtle" color="slate" aria-label={label}><IconDotsVertical size={20} aria-hidden /></ActionIcon>
      </Menu.Target>
      <Menu.Dropdown>
        {items.map((i) => (
          <Menu.Item key={i.label} leftSection={i.icon} color={i.danger ? 'red' : undefined} onClick={i.onClick} style={{ minBlockSize: 44 }}>{i.label}</Menu.Item>
        ))}
      </Menu.Dropdown>
    </Menu>
  );
}
