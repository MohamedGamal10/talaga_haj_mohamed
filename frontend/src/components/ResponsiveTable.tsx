import { Skeleton, Stack, Text } from '@mantine/core';
import { useMediaQuery } from '@mantine/hooks';
import type { ReactNode } from 'react';
import './ResponsiveTable.css';

export interface Column<T> {
  key: string;
  /** Include the unit here, e.g. «الوزن (كجم)»: units never repeat in the cells. */
  header: string;
  render: (row: T) => ReactNode;
  /** End-aligned, tabular, never wraps. */
  numeric?: boolean;
}

export interface ResponsiveTableProps<T> {
  /** Accessible name of the table / list. */
  label: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string | number;
  loading?: boolean;
  empty: { text: string; action?: ReactNode };
  /** The ⋮ menu etc. At the inline end of a card's first line; the last column of the table. */
  rowActions?: (row: T) => ReactNode;
  rowActionsHeader?: string;
}

const PLACEHOLDER_ROWS = 5;

/**
 * Phone (< 768 px): one card per row. Tablet: table scrolling inside its box, first column fixed.
 * Laptop: the same table with a sticky header. The first column is the card's title line.
 */
export function ResponsiveTable<T>({ label, columns, rows, rowKey, loading = false, empty, rowActions, rowActionsHeader = 'إجراءات' }: ResponsiveTableProps<T>) {
  const wide = useMediaQuery('(min-width: 48em)', false, { getInitialValueInEffect: false });

  if (loading) {
    return (
      <Stack gap="sm" role="status" aria-label="جارٍ التحميل" data-testid="table-loading">
        {Array.from({ length: PLACEHOLDER_ROWS }, (_, i) => <Skeleton key={i} h={wide ? 44 : 120} radius="md" />)}
      </Stack>
    );
  }
  if (rows.length === 0) {
    return (
      <Stack align="center" gap="md" py="xl" className="rt-empty">
        <Text c="slate.6">{empty.text}</Text>
        {empty.action}
      </Stack>
    );
  }

  if (!wide) {
    const [first, ...rest] = columns;
    return (
      <ul className="rt-cards" aria-label={label}>
        {rows.map((row) => (
          <li key={rowKey(row)} className="rt-card">
            <div className="rt-card-head">
              <strong>{first?.render(row)}</strong>
              {rowActions?.(row)}
            </div>
            <dl className="rt-card-body">
              {rest.map((c) => (
                <div key={c.key} className="rt-card-field">
                  <dt>{c.header}</dt>
                  <dd className={c.numeric ? 'rt-numeric' : undefined}>{c.render(row)}</dd>
                </div>
              ))}
            </dl>
          </li>
        ))}
      </ul>
    );
  }

  return (
    <div className="rt-scroll">
      <table className="rt-table" aria-label={label}>
        <thead>
          <tr>
            {columns.map((c) => <th key={c.key} scope="col" className={c.numeric ? 'rt-numeric' : undefined}>{c.header}</th>)}
            {rowActions && <th scope="col"><span className="rt-sr">{rowActionsHeader}</span></th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)}>
              {columns.map((c) => <td key={c.key} className={c.numeric ? 'rt-numeric' : undefined}>{c.render(row)}</td>)}
              {rowActions && <td>{rowActions(row)}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
