/** News: Indonesian business headlines matched to stocks and topics, and the
 * policy timeline. */
import { useState } from 'react'
import type { NewsScope, NewsTopic } from '../api'
import NewsList, { TOPIC_LABELS } from '../components/news/NewsList'
import PolicyTimeline from '../components/news/PolicyTimeline'
import WorldWeek from '../components/news/WorldWeek'
import SubTabs from '../components/SubTabs'
import Pagination from '../components/Pagination'
import PageHeader from '../components/ui/PageHeader'
import { useNews, useNewsSources } from '../hooks'
import { fmtTimeAgo } from '../lib/format'
import { isBool, isString, useStoredState } from '../lib/storedState'

const PAGE = 30
const SCOPES: { value: NewsScope; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'mine', label: 'My stocks' },
  { value: 'holdings', label: 'Holdings' },
  { value: 'watchlist', label: 'Watchlist' },
]
// The sectors stock profiles use.
const SECTORS = [
  'Basic Materials',
  'Communication Services',
  'Consumer Cyclical',
  'Consumer Defensive',
  'Energy',
  'Financial Services',
  'Healthcare',
  'Industrials',
  'Real Estate',
  'Technology',
  'Utilities',
]
const TOPICS = Object.keys(TOPIC_LABELS).filter((t): t is NewsTopic => t in TOPIC_LABELS)

type View = 'headlines' | 'policy' | 'world'
const VIEWS: { value: View; label: string }[] = [
  { value: 'headlines', label: 'Headlines' },
  { value: 'policy', label: 'Policy timeline' },
  { value: 'world', label: 'World this week' },
]

export default function News() {
  const [raw, setView] = useStoredState<string>('news.view', 'headlines', isString)
  const view = VIEWS.find((v) => v.value === raw)?.value ?? 'headlines'
  return (
    <div className="page">
      <PageHeader
        title="News"
        subtitle="Business headlines matched to IDX stocks, government policy and world events"
      />
      <div className="mb-4">
        <SubTabs options={VIEWS} value={view} onChange={setView} />
      </div>
      {view === 'policy' ? (
        <PolicyTimeline />
      ) : view === 'world' ? (
        <WorldWeek />
      ) : (
        <Headlines />
      )}
    </div>
  )
}

function Headlines() {
  const [scopeRaw, setScope] = useStoredState<string>('news.scope', 'all', isString)
  const scope = SCOPES.find((s) => s.value === scopeRaw)?.value ?? 'all'
  const [stocksOnly, setStocksOnly] = useStoredState('news.stocksOnly', true, isBool)
  const [topic, setTopic] = useState('')
  const [source, setSource] = useState('')
  const [sector, setSector] = useState('')
  const [q, setQ] = useState('')
  const [page, setPage] = useState(0)
  const sources = useNewsSources().data ?? []
  const { data, isLoading } = useNews({
    scope,
    topic: TOPICS.find((t) => t === topic),
    source: sources.find((s) => s.source === source)?.source,
    q: q.trim() || undefined,
    sector: sector || undefined,
    with_stocks: scope === 'all' && stocksOnly,
    limit: PAGE,
    offset: page * PAGE,
  })
  const reset =
    <T,>(set: (v: T) => void) =>
    (v: T) => {
      set(v)
      setPage(0)
    }

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div role="radiogroup" aria-label="Which stocks" className="segmented">
          {SCOPES.map((s) => (
            <button
              key={s.value}
              role="radio"
              aria-checked={scope === s.value}
              onClick={() => reset(setScope)(s.value)}
              className="segment"
            >
              {s.label}
            </button>
          ))}
        </div>
        <select
          value={topic}
          onChange={(e) => reset(setTopic)(e.target.value)}
          aria-label="Topic"
          className="input input-sm w-auto"
        >
          <option value="">All topics</option>
          {TOPICS.map((t) => (
            <option key={t} value={t}>
              {TOPIC_LABELS[t]}
            </option>
          ))}
        </select>
        <select
          value={sector}
          onChange={(e) => reset(setSector)(e.target.value)}
          aria-label="Sector"
          className="input input-sm w-auto"
        >
          <option value="">All sectors</option>
          {SECTORS.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <select
          value={source}
          onChange={(e) => reset(setSource)(e.target.value)}
          aria-label="Source"
          className="input input-sm w-auto"
        >
          <option value="">All sources</option>
          {sources.map((s) => (
            <option key={s.source} value={s.source}>
              {s.name}
            </option>
          ))}
        </select>
        {scope === 'all' && (
          <label className="flex items-center gap-1.5 text-xs text-muted">
            <input
              type="checkbox"
              checked={stocksOnly}
              onChange={(e) => reset(setStocksOnly)(e.target.checked)}
            />
            IDX stocks only
          </label>
        )}
        <input
          value={q}
          onChange={(e) => reset(setQ)(e.target.value)}
          placeholder="Search headlines"
          aria-label="Search headlines"
          className="input input-sm w-48"
        />
        {data?.last_fetched_at && (
          <span className="text-2xs text-subtle">
            Updated {fmtTimeAgo(data.last_fetched_at)}
          </span>
        )}
      </div>
      <section className="surface overflow-hidden">
        <NewsList
          items={data?.items}
          isLoading={isLoading}
          empty={
            scope !== 'all'
              ? 'No recent headlines mention the stocks you hold or watch.'
              : stocksOnly
                ? 'No recent headlines mention an IDX stock. Untick "IDX stocks only" for all news.'
                : 'No headlines yet. The worker fetches them every 30 minutes (06:00-22:00).'
          }
        />
      </section>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-2xs text-subtle">
        <span>
          Headlines and summaries from{' '}
          {sources.map((s, i) => (
            <span key={s.source}>
              {i > 0 && (i === sources.length - 1 ? ' and ' : ', ')}
              <a
                href={s.url}
                target="_blank"
                rel="noopener noreferrer"
                className="underline"
              >
                {s.name}
              </a>
            </span>
          ))}
          ; the full stories are on their sites.
        </span>
        {data && (
          <Pagination
            page={page}
            pageCount={Math.ceil(data.total / PAGE)}
            onChange={setPage}
          />
        )}
      </div>
    </>
  )
}
