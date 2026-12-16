import { useQuery } from '@tanstack/react-query';
import { useEffect } from 'react';
import { api } from '../api/client';

export const COUNT_REFRESH_MS = 60_000;

/**
 * How many Exits wait for review. Staff only: pass `enabled=false` for a clerk and nothing is requested.
 * Refreshes on window focus and every 60 s while the tab is visible (TanStack stops the timer in a hidden tab).
 * The key starts with '/api/review-queue', so every existing `invalidateQueries({queryKey: ['/api/review-queue']})`
 * (Exit form save, delete, price, confirm) refreshes it too.
 */
export function useReviewCount(enabled: boolean) {
  const query = useQuery({
    queryKey: ['/api/review-queue', 'count'],
    queryFn: ({ signal }) => api.get<{ count: number }>('/api/review-queue/count', { signal }),
    enabled,
    refetchInterval: COUNT_REFRESH_MS,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: 'always',
    staleTime: 0,
  });
  // TanStack v5 only listens to tab visibility; also refresh when the window itself regains focus.
  const { refetch } = query;
  useEffect(() => {
    if (!enabled) return undefined;
    const onFocus = () => { void refetch(); };
    window.addEventListener('focus', onFocus);
    return () => { window.removeEventListener('focus', onFocus); };
  }, [enabled, refetch]);
  return query;
}
