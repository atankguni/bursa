/**
 * Exposure check (no AI): per holding or watched stock, the rating next to the
 * recent news and its AI readings, policy news, economy tailwinds and headwinds,
 * and this week's world events; and whether they line up.
 */
import { lazy, Suspense, useState } from 'react'
import { Radar } from 'lucide-react'
import type { ExposureRow, ExposureScope } from '../../api'
import type { StockLike } from '../StockDetailModal'
import { useExposure } from '../../hooks'
import { ratingLabel, ratingTone } from '../../lib/ratings'
import EmptyState from '../ui/EmptyState'
import { SkeletonRows } from '../ui/Skeleton'

const StockDetailModal = lazy(() => import('../StockDetailModal'))

const LEAN = {
  positive: { label: 'Leans positive', tone: 'text-bull' },
  negative: { label: 'Leans negative', tone: 'text-bear' },
  mixed: { label: 'Mixed', tone: 'text-amber-600' },
  quiet: { label: 'Quiet', tone: 'text-subtle' },
} as const

function Evidence({ r }: { r: ExposureRow }) {
  const bits: string[] = []
  if (r.news)
    bits.push(
      `${r.news} headline${r.news === 1 ? '' : 's'}` +
        (r.news_positive || r.news_negative
          ? ` (${r.news_positive} good, ${r.news_negative} bad)`
          : ''),
    )
  if (r.policy) bits.push(`${r.policy} policy`)
  if (r.tailwinds.length) bits.push(`tailwind: ${r.tailwinds.join(', ')}`)
  if (r.headwinds.length) bits.push(`headwind: ${r.headwinds.join(', ')}`)
  if (r.world.length) bits.push(`world: ${r.world.join('; ')}`)
  return <span>{bits.join(' · ') || 'Nothing recent'}</span>
}

export default function ExposurePanel({
  scope,
  title,
  ideas = false,
}: {
  scope: ExposureScope
  title: string
  /** Only the stocks where rating and evidence line up. */
  ideas?: boolean | undefined
}) {
  const { data, isLoading } = useExposure(scope)
  const [open, setOpen] = useState<StockLike | null>(null)
  const rows = (data?.rows ?? []).filter((r) => !ideas || r.lines_up)
  return (
    <section>
      <h3 className="section-title mb-1">{title}</h3>
      <div className="surface overflow-hidden">
        {isLoading ? (
          <SkeletonRows rows={3} />
        ) : !rows.length ? (
          <EmptyState
            icon={Radar}
            title={ideas ? 'Nothing lines up' : 'Nothing to check'}
          >
            {ideas
              ? 'No watched stock has a rating and recent evidence pointing the same way.'
              : 'Add holdings to see which ones current news and events touch.'}
          </EmptyState>
        ) : (
          <ul className="divide-y divide-line">
            {rows.map((r) => {
              const lean = LEAN[r.lean]
              return (
                <li key={r.ticker} className="flex items-start gap-3 px-3 py-2">
                  <button
                    onClick={() =>
                      setOpen({
                        ticker: r.ticker,
                        name: r.name,
                        indices: [],
                        last_price: null,
                      })
                    }
                    className="w-16 shrink-0 text-left text-sm font-semibold text-ink hover:text-accent"
                  >
                    {r.ticker}
                  </button>
                  <div className="min-w-0 flex-1 text-2xs text-muted">
                    <div className="truncate text-xs text-ink">{r.name}</div>
                    <Evidence r={r} />
                  </div>
                  <div className="shrink-0 text-right text-2xs">
                    <div className={r.rating ? ratingTone(r.rating) : 'text-subtle'}>
                      {r.rating ? ratingLabel(r.rating) : 'Not rated'}
                    </div>
                    <div className={`font-medium ${lean.tone}`}>{lean.label}</div>
                    {r.lines_up && (
                      <div
                        className={`font-semibold ${r.lines_up === 'buy' ? 'text-bull' : 'text-bear'}`}
                      >
                        {r.lines_up === 'buy' ? 'Lines up: buy' : 'Lines up: caution'}
                      </div>
                    )}
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </div>
      <p className="mt-1 text-2xs text-subtle">{data?.how_to_read}</p>
      {open && (
        <Suspense fallback={null}>
          <StockDetailModal
            stock={open}
            initialTab="recommendation"
            onClose={() => setOpen(null)}
          />
        </Suspense>
      )}
    </section>
  )
}
