import { Button, Group, Text } from '@mantine/core';
import { IconChevronLeft, IconChevronRight } from '@tabler/icons-react';
import { formatNumber } from '../format';

/** «السابق / التالي» with 44 px buttons. In RTL, «السابق» is at the inline start (right). */
export function Pagination({ page, total, pageSize, onPage }: { page: number; total: number; pageSize: number; onPage: (page: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <Group justify="space-between" mt="md" wrap="nowrap">
      <Button variant="default" disabled={page <= 1} leftSection={<IconChevronRight size={20} aria-hidden />} onClick={() => { onPage(page - 1); }}>
        السابق
      </Button>
      <Text className="numeric" aria-live="polite">{`صفحة ${formatNumber(page)} من ${formatNumber(pages)}`}</Text>
      <Button variant="default" disabled={page >= pages} rightSection={<IconChevronLeft size={20} aria-hidden />} onClick={() => { onPage(page + 1); }}>
        التالي
      </Button>
    </Group>
  );
}
