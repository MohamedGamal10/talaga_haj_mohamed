import { keepPreviousData, QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { api } from './client';
import { useAuth } from '../auth/AuthProvider';
import type { ReferenceItem } from '../forms/referenceOptions';

/** Query params as the API takes them; empty values are left out of the request. */
export type Params = Record<string, string | number | undefined>;

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      // The API client already retries reads on network errors; a second layer would only slow the error down.
      queries: { retry: false, staleTime: 30_000, refetchOnWindowFocus: true },
    },
  });
}

function ClearOnSignOut() {
  const { state } = useAuth();
  const client = useQueryClient();
  useEffect(() => {
    if (state.status === 'signedOut') client.clear(); // nothing of the last user may show to the next
  }, [state.status, client]);
  return null;
}

/** One cache for the app. Sits inside AuthProvider; the cache is emptied when the user signs out. */
export function QueryProvider({ children }: { children: ReactNode }) {
  const [client] = useState(makeQueryClient);
  return (
    <QueryClientProvider client={client}>
      <ClearOnSignOut />
      {children}
    </QueryClientProvider>
  );
}

/**
 * GET a list (or any read) with caching. The key is the path plus the params, so a change of filter or page
 * is a new key. While the next page loads the previous one stays on screen (`isPlaceholderData`).
 * After a write, call `queryClient.invalidateQueries({ queryKey: [path] })` to refresh every view of that path.
 */
export function useApiQuery<T>(path: string, params: Params = {}, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: [path, params],
    queryFn: ({ signal }) => api.get<T>(path, { query: params, signal }),
    placeholderData: keepPreviousData,
    ...options,
  });
}

const REFERENCE_PAGE = 200; // the backend's largest page_size

/** Every row of a reference list (Sellers, Buyers, Potato types): pages of 200 are fetched until `total` is reached, cached as one query. */
export function useReference(path: '/api/sellers' | '/api/buyers' | '/api/potato-types') {
  const query = useQuery({
    queryKey: [path, { page_size: REFERENCE_PAGE, all: true }],
    queryFn: async ({ signal }) => {
      const first = await api.get<Page<ReferenceItem>>(path, { query: { page_size: REFERENCE_PAGE, page: 1 }, signal });
      const items = [...first.items];
      for (let page = 2; items.length < first.total && page <= Math.ceil(first.total / REFERENCE_PAGE); page += 1) {
        const next = await api.get<Page<ReferenceItem>>(path, { query: { page_size: REFERENCE_PAGE, page }, signal });
        if (next.items.length === 0) break;
        items.push(...next.items);
      }
      return { ...first, items };
    },
    placeholderData: keepPreviousData,
  });
  const items = query.data?.items;
  const names = useMemo(() => new Map(items?.map((i) => [i.id, i.name])), [items]);
  return { ...query, items: items ?? [], names };
}
