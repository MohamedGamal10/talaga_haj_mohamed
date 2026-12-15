import { keepPreviousData, QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useMemo, useState, type ReactNode } from 'react';
import { api } from './client';
import { useAuth } from '../auth/AuthProvider';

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

/** All rows of a short reference list (Sellers, Buyers, Potato types): one request of up to 200, cached. */
export function useReference(path: '/api/sellers' | '/api/buyers' | '/api/potato-types') {
  const query = useApiQuery<Page<{ id: number; name: string }>>(path, { page_size: 200 });
  const items = query.data?.items;
  const names = useMemo(() => new Map(items?.map((i) => [i.id, i.name])), [items]);
  return { ...query, items: items ?? [], names };
}
