// News: headlines from Indonesian business-news feeds, matched to stocks and topics.
import { api } from './client'
import type {
  NewsExplanation,
  NewsPage,
  NewsPolicyKind,
  NewsScope,
  NewsSource,
  NewsSourceInfo,
  NewsTheme,
  WorldEvent,
  WorldWeek,
  NewsTopic,
} from './types'

export interface NewsFilters {
  scope?: NewsScope | undefined
  ticker?: string | undefined
  topic?: NewsTopic | undefined
  source?: NewsSource | undefined
  q?: string | undefined
  /** Only headlines that mention an IDX stock (with scope all). */
  with_stocks?: boolean | undefined
  /** Headlines that mention a stock in this sector (e.g. "Energy"). */
  sector?: string | undefined
  /** Only government policy and regulation. */
  policy?: boolean | undefined
  policy_kind?: NewsPolicyKind | undefined
  /** A theme code (fetchNewsThemes). */
  theme?: string | undefined
  world_event?: WorldEvent | undefined
  /** Policy headlines for this stock: about its themes, or naming it. */
  affects?: string | undefined
  limit?: number
  offset?: number
}

export async function fetchNews(filters: NewsFilters): Promise<NewsPage> {
  const params = Object.fromEntries(
    Object.entries(filters).filter(([, v]) => v !== undefined && v !== ''),
  )
  const { data } = await api.get<NewsPage>('/api/news', { params })
  return data
}

/** Big global events of the last `days` and how they reach IDX stocks. */
export async function fetchWorldWeek(days: number): Promise<WorldWeek> {
  const { data } = await api.get<WorldWeek>('/api/news/world', { params: { days } })
  return data
}

/** The parts of the market policy news is tagged with, and their stocks. */
export async function fetchNewsThemes(): Promise<NewsTheme[]> {
  const { data } = await api.get<NewsTheme[]>('/api/news/themes')
  return data
}

export async function fetchNewsSources(): Promise<NewsSourceInfo[]> {
  const { data } = await api.get<NewsSourceInfo[]>('/api/news/sources')
  return data
}

/** The AI's reading of a headline (stored after the first request). */
export async function explainNews(id: string): Promise<NewsExplanation> {
  const { data } = await api.post<NewsExplanation>(`/api/news/${id}/explain`)
  return data
}
