import { useQuery } from '@tanstack/react-query'
import { fetchNews, fetchNewsSources, fetchNewsThemes, type NewsFilters } from '../api'

export const newsKeys = {
  list: (f: NewsFilters) => ['news', f] as const,
  sources: ['news', 'sources'] as const,
  themes: ['news', 'themes'] as const,
}

/** Headlines; refreshed every 5 minutes while open (the worker fetches every 30). */
export const useNews = (f: NewsFilters, enabled = true) =>
  useQuery({
    queryKey: newsKeys.list(f),
    queryFn: () => fetchNews(f),
    placeholderData: (prev) => prev,
    refetchInterval: 5 * 60_000,
    enabled,
  })

export const useNewsSources = () =>
  useQuery({ queryKey: newsKeys.sources, queryFn: fetchNewsSources, staleTime: Infinity })

/** Theme labels and stocks change only with the code (or new stock profiles). */
export const useNewsThemes = () =>
  useQuery({
    queryKey: newsKeys.themes,
    queryFn: fetchNewsThemes,
    staleTime: 60 * 60_000,
  })
