import { useCallback, useMemo } from 'react';
import { useSearchParams } from 'react-router';

export const PAGE_SIZE = 50;

/**
 * Page and filters of a list live in the address, so the back button and a shared link restore the view.
 * `keys` are the filter names, equal to the API's query names. Every change is a new history entry.
 */
export function useUrlList<K extends string>(keys: readonly K[]) {
  const [search, setSearch] = useSearchParams();

  const filters = useMemo(() => {
    const out = {} as Record<K, string>;
    for (const key of keys) out[key] = search.get(key) ?? '';
    return out;
  }, [search, keys]);
  const pageValue = Number(search.get('page'));
  const page = Number.isInteger(pageValue) && pageValue >= 1 ? pageValue : 1;

  /** Changing a filter goes back to page 1. */
  const setFilters = useCallback((patch: Partial<Record<K, string>>) => {
    const next = new URLSearchParams(search);
    for (const [key, value] of Object.entries<string | undefined>(patch)) {
      if (value) next.set(key, value); else next.delete(key);
    }
    next.delete('page');
    setSearch(next);
  }, [search, setSearch]);

  const setPage = useCallback((value: number) => {
    const next = new URLSearchParams(search);
    if (value <= 1) next.delete('page'); else next.set('page', String(value));
    setSearch(next);
  }, [search, setSearch]);

  const activeCount = keys.filter((k) => filters[k] !== '').length;
  return { filters, page, setFilters, setPage, activeCount };
}
