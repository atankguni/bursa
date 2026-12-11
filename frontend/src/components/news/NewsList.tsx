/**
 * A list of headlines: source and time, the title linking to the article, the
 * feed's summary, the stocks and topics matched, and "Explain" for the AI's
 * reading (made once per article, then shown to everyone).
 */
import { lazy, Suspense, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ExternalLink, Newspaper, Sparkles } from 'lucide-react'
import {
  explainNews,
  fetchStock,
  type NewsExplanation,
  type NewsItem,
  type NewsPolicyKind,
  type NewsTopic,
  type Stock,
  type WorldEvent,
} from '../../api'
import { errorMessage } from '../../api/client'
import { useNewsThemes } from '../../hooks'
import { fmtShortDateTime, fmtTimeAgo } from '../../lib/format'
import { useToast } from '../../lib/toast'
import EmptyState from '../ui/EmptyState'
import { SkeletonRows } from '../ui/Skeleton'

// Lazy: the stock pop-up shows this list itself (no import cycle).
const StockDetailModal = lazy(() => import('../StockDetailModal'))

export const TOPIC_LABELS: Record<NewsTopic, string> = {
  results: 'Results',
  dividend: 'Dividend',
  rights_issue: 'Rights issue',
  buyback: 'Buyback',
  suspension: 'Suspension',
  corporate_action: 'Corporate action',
  agm: 'AGM (RUPS)',
  policy: 'Policy',
  macro: 'Economy',
  commodity: 'Commodities',
  global: 'Global',
}

export const POLICY_KIND_LABELS: Record<NewsPolicyKind, string> = {
  export: 'Export rules',
  tax: 'Tax and excise',
  subsidy: 'Subsidies and incentives',
  royalty: 'Royalties and DMO',
  trade: 'Import rules and tariffs',
  price: 'Price controls',
  permit: 'Permits and quotas',
  market_rule: 'OJK / IDX rules',
}

export const WORLD_EVENT_LABELS: Record<WorldEvent, string> = {
  war: 'War and conflict',
  sanctions: 'Sanctions',
  trade: 'Trade disputes and tariffs',
  central_bank: 'Central banks',
  china: "China's economy",
  opec: 'OPEC and oil supply',
}

const COMPANY_EVENTS: NewsTopic[] = [
  'results',
  'dividend',
  'rights_issue',
  'buyback',
  'suspension',
  'corporate_action',
  'agm',
]

const EFFECT_STYLE = {
  positive: 'text-bull',
  negative: 'text-bear',
  mixed: 'text-amber-600 dark:text-amber-400',
  unclear: 'text-muted',
} as const

function Reading({ data }: { data: NewsExplanation }) {
  return (
    <div className="mt-2 rounded-md border border-line bg-panelalt/50 px-3 py-2 text-xs">
      <p className="mb-1 flex items-center gap-1 text-2xs font-medium text-subtle">
        <Sparkles size={12} /> AI reading of the headline and summary
      </p>
      <p className="text-ink">{data.summary}</p>
      {data.policy && (
        <dl className="mt-1.5 grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5">
          <dt className="text-subtle">What changed</dt>
          <dd className="text-ink">{data.policy.what_changed}</dd>
          <dt className="text-subtle">Starts</dt>
          <dd className="text-ink">{data.policy.starts ?? 'Not stated in the news'}</dd>
          {data.policy.gains.length > 0 && (
            <>
              <dt className="text-subtle">Gains</dt>
              <dd className="text-bull">{data.policy.gains.join(', ')}</dd>
            </>
          )}
          {data.policy.loses.length > 0 && (
            <>
              <dt className="text-subtle">Loses</dt>
              <dd className="text-bear">{data.policy.loses.join(', ')}</dd>
            </>
          )}
        </dl>
      )}
      {data.effects.length > 0 && (
        <ul className="mt-1.5 space-y-0.5">
          {data.effects.map((e) => (
            <li key={e.ticker}>
              <span className="font-semibold">{e.ticker}</span>{' '}
              <span className={`font-medium ${EFFECT_STYLE[e.effect]}`}>{e.effect}</span>
              {e.why && <span className="text-muted">: {e.why}</span>}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-1.5 text-2xs text-subtle">
        Context from the news only, not a buy or sell call. Check the article.
      </p>
    </div>
  )
}

function Article({
  item,
  onTicker,
  hideTicker,
}: {
  item: NewsItem
  onTicker: (ticker: string) => void
  hideTicker?: string | undefined
}) {
  const qc = useQueryClient()
  const { toast } = useToast()
  const [reading, setReading] = useState<NewsExplanation | null>(item.explanation ?? null)
  const explain = useMutation({
    mutationFn: () => explainNews(item.id),
    onSuccess: (data) => {
      setReading(data)
      void qc.invalidateQueries({ queryKey: ['news'] })
      void qc.invalidateQueries({ queryKey: ['assistant', 'status'] })
    },
    onError: (e) => toast(errorMessage(e, "Couldn't explain this headline."), 'error'),
  })
  const event = item.topics.some((t) => COMPANY_EVENTS.includes(t))
  const themes = useNewsThemes().data
  const themeLabel = (code: string) => themes?.find((t) => t.code === code)?.label ?? code
  const tickers = item.tickers.filter((t) => t !== hideTicker)

  return (
    <li className="px-4 py-3">
      <div className="flex items-center gap-2 text-2xs text-subtle">
        <span className="font-medium text-muted">{item.source_name}</span>
        <span title={fmtShortDateTime(item.published_at)}>
          {fmtTimeAgo(item.published_at)}
        </span>
        {event && (
          <span className="rounded-xs bg-accent/10 px-1.5 py-px font-medium text-accent">
            Company event
          </span>
        )}
        {item.world_events.map((e) => (
          <span
            key={e}
            className="rounded-xs bg-sky-500/15 px-1.5 py-px font-medium text-sky-700 dark:text-sky-400"
          >
            World · {WORLD_EVENT_LABELS[e]}
          </span>
        ))}
        {item.policy_kinds.map((k) => (
          <span
            key={k}
            className="rounded-xs bg-amber-500/15 px-1.5 py-px font-medium text-amber-700 dark:text-amber-400"
          >
            Policy · {POLICY_KIND_LABELS[k]}
          </span>
        ))}
      </div>
      <a
        href={item.url}
        target="_blank"
        rel="noopener noreferrer"
        className="group mt-0.5 block text-sm font-medium text-ink hover:underline"
      >
        {item.title}
        <ExternalLink
          size={12}
          className="ml-1 inline text-subtle opacity-0 transition group-hover:opacity-100"
        />
      </a>
      {item.summary && (
        <p className="mt-0.5 line-clamp-2 text-xs text-muted">{item.summary}</p>
      )}
      <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
        {tickers.map((t) => (
          <button
            key={t}
            onClick={() => onTicker(t)}
            className="rounded-xs bg-panelalt px-1.5 py-0.5 text-2xs font-semibold text-ink ring-1 ring-line hover:ring-line-strong"
          >
            {t}
          </button>
        ))}
        {item.topics.map((t) => (
          <span key={t} className="text-2xs text-subtle">
            #{TOPIC_LABELS[t]}
          </span>
        ))}
        {item.themes.map((t) => (
          <span key={t} className="text-2xs text-subtle">
            · {themeLabel(t)}
          </span>
        ))}
        {!reading && (
          <button
            onClick={() => explain.mutate()}
            disabled={explain.isPending}
            className="ml-auto flex items-center gap-1 rounded-sm px-2 py-0.5 text-2xs font-medium text-muted ring-1 ring-line-strong transition hover:bg-panelalt hover:text-ink"
            title="Ask the AI what this means for the stocks (uses one assistant question, once per headline)"
          >
            <Sparkles size={12} /> {explain.isPending ? 'Explaining…' : 'Explain'}
          </button>
        )}
      </div>
      {reading && <Reading data={reading} />}
    </li>
  )
}

export default function NewsList({
  items,
  isLoading,
  empty,
  hideTicker,
}: {
  items: NewsItem[] | undefined
  isLoading: boolean
  /** What to say when there are no headlines. */
  empty: string
  /** On a stock's own page, don't repeat its code on every headline. */
  hideTicker?: string | undefined
}) {
  const { toast } = useToast()
  const [stock, setStock] = useState<Stock | null>(null)
  const open = (ticker: string) => {
    fetchStock(ticker)
      .then(setStock)
      .catch((e: unknown) => toast(errorMessage(e, `Couldn't open ${ticker}.`), 'error'))
  }

  if (isLoading) return <SkeletonRows rows={4} />
  if (!items?.length)
    return (
      <EmptyState icon={Newspaper} title="No news">
        {empty}
      </EmptyState>
    )
  return (
    <>
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <Article key={item.id} item={item} onTicker={open} hideTicker={hideTicker} />
        ))}
      </ul>
      {stock && (
        <Suspense fallback={null}>
          <StockDetailModal stock={stock} onClose={() => setStock(null)} />
        </Suspense>
      )}
    </>
  )
}
