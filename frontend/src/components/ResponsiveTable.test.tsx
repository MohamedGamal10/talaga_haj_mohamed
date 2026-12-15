import { DirectionProvider, MantineProvider } from '@mantine/core';
import { render, screen, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { theme } from '../theme';
import { setViewport } from '../test/viewport';
import { ResponsiveTable, type Column } from './ResponsiveTable';

interface Row { id: number; date: string; seller: string; weight: number }
const columns: Column<Row>[] = [
  { key: 'date', header: 'التاريخ', render: (r) => r.date },
  { key: 'seller', header: 'البائع', render: (r) => r.seller },
  { key: 'weight', header: 'الوزن (كجم)', numeric: true, render: (r) => String(r.weight) },
];
const rows: Row[] = [
  { id: 1, date: '٠١/٠١/٢٠٢٦', seller: 'أحمد', weight: 100 },
  { id: 2, date: '٠٢/٠١/٢٠٢٦', seller: 'محمود', weight: 250 },
];

function show(props: Partial<React.ComponentProps<typeof ResponsiveTable<Row>>> = {}) {
  return render(
    <DirectionProvider initialDirection="rtl" detectDirection={false}>
      <MantineProvider theme={theme} forceColorScheme="light">
        <ResponsiveTable label="الدخول" columns={columns} rows={rows} rowKey={(r) => r.id}
          empty={{ text: 'لا توجد بيانات', action: <button>إضافة</button> }} {...props} />
      </MantineProvider>
    </DirectionProvider>,
  );
}

describe('ResponsiveTable', () => {
  it('shows one card per row on a phone, each value under its column header', () => {
    setViewport(375);
    show();

    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    const cards = screen.getAllByRole('listitem');
    expect(cards).toHaveLength(2);
    expect(within(cards[0] as HTMLElement).getByText('البائع')).toBeInTheDocument();
    expect(within(cards[0] as HTMLElement).getByText('أحمد')).toBeInTheDocument();
    expect(within(cards[0] as HTMLElement).getByText('الوزن (كجم)')).toBeInTheDocument();
    expect(within(cards[0] as HTMLElement).getByText('100')).toBeInTheDocument();
  });

  it('shows a real table with column headers on a tablet and a laptop', () => {
    for (const width of [768, 1366]) {
      setViewport(width);
      const { unmount } = show();
      const table = screen.getByRole('table', { name: 'الدخول' });
      expect(within(table).getAllByRole('columnheader').map((h) => h.textContent)).toEqual(['التاريخ', 'البائع', 'الوزن (كجم)']);
      expect(within(table).getAllByRole('row')).toHaveLength(3);
      unmount();
    }
  });

  it('marks numeric cells so they are end-aligned and tabular', () => {
    setViewport(1366);
    show();
    expect(screen.getByRole('cell', { name: '100' })).toHaveClass('rt-numeric');
    expect(screen.getByRole('columnheader', { name: 'الوزن (كجم)' })).toHaveClass('rt-numeric');
  });

  it('shows placeholder rows while loading', () => {
    show({ rows: [], loading: true });
    expect(screen.getByRole('status', { name: 'جارٍ التحميل' })).toBeInTheDocument();
    expect(screen.queryByText('لا توجد بيانات')).not.toBeInTheDocument();
  });

  it('shows the empty sentence and the main action when there are no rows', () => {
    show({ rows: [] });
    expect(screen.getByText('لا توجد بيانات')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'إضافة' })).toBeInTheDocument();
  });

  it('puts the row actions at the inline end of the card', () => {
    show({ rowActions: (r) => <button>خيارات {r.id}</button> });
    expect(within(screen.getAllByRole('listitem')[1] as HTMLElement).getByRole('button', { name: 'خيارات 2' })).toBeInTheDocument();
  });
});
