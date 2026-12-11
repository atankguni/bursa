/**
 * Past AI views (buy / hold / sell from the stock pop-up) and what the price did
 * over the next 20 trading days against IHSG: the advisor's track record.
 */
import { lazy, Suspense, useState } from 'react'
import { Sparkles } from 'lucide-react'
import type { AdviceOutcome } from '../api'
import { VIEW } from '../components/advisor/views'
import type { StockLike } from '../components/StockDetailModal'
import EmptyState from '../components/ui/EmptyState'
import PageHeader from '../components/ui/PageHeader'
import { SkeletonRows } from '../components/ui/Skeleton'
import { useAdviceTrackRecord } from '../hooks'
import { fmtDay, fmtPrice } from '../lib/format'

const StockDetailModal = lazy(() => import('../components/StockDetailModal'))

const pct = (v: number | null | undefined) =>
  v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`
const tone = (v: number | null | undefined) =>
  v == null ? 'text-subtle' : v > 0 ? 'text-bull' : v < 0 ? 'text-bear' : 'text-muted'

function Verdict({ o }: { o: AdviceOutcome }) {
  if (o.view === 'hold') return <span className="text-subtle">—</span>
  if (o.went_its_way == null) return <span className="text-subtle">Pending</span>
  return o.went_its_way ? (
    <span className="text-bull">Went its way</span>
  ) : (
    <span className="text-bear">Didn&rsquo;t</span>
  )
}

export default function AdviceHistory() {
  const { data, isLoading } = useAdviceTrackRecord()
  const [open, setOpen] = useState<StockLike | null>(null)
  return (
    <main className="page">
      <PageHeader
        title="AI views"
        subtitle="Your past second opinions and what the price did after"
      />
      {isLoading ? (
        <div className="surface">
          <SkeletonRows />
        </div>
      ) : !data?.outcomes.length ? (
        <div className="surface">
          <EmptyState icon={Sparkles} title="No AI views yet">
            Open a stock, go to its Signal tab and choose &ldquo;Get AI view&rdquo;. Each
            view is kept here with the price at the time.
          </EmptyState>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-3">
            {data.views.map((v) => (
              <div key={v.view} className="surface px-4 py-3">
                <div className="flex items-baseline justify-between">
                  <span
                    className={`rounded-xs px-2 py-0.5 text-xs font-semibold ${VIEW[v.view].tone}`}
                  >
                    {VIEW[v.view].label}
                  </span>
                  <span className="text-2xs text-subtle">
                    {v.n} view{v.n === 1 ? '' : 's'}, {v.matured} after 1M
                  </span>
                </div>
                <dl className="mt-2 grid grid-cols-2 gap-1 text-xs">
                  <dt className="text-muted">Avg 1M</dt>
                  <dd className={`text-right tabular-nums ${tone(v.avg_1m)}`}>
                    {pct(v.avg_1m)}
                  </dd>
                  <dt className="text-muted">vs IHSG</dt>
                  <dd className={`text-right tabular-nums ${tone(v.avg_vs_index)}`}>
                    {pct(v.avg_vs_index)}
                  </dd>
                  {v.view !== 'hold' && (
                    <>
                      <dt className="text-muted">Went its way</dt>
                      <dd className="text-right tabular-nums text-ink">
                        {v.matured ? `${v.went_its_way} of ${v.matured}` : '—'}
                      </dd>
                    </>
                  )}
                </dl>
              </div>
            ))}
          </div>

          <div className="surface overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-2xs uppercase tracking-wide text-subtle">
                <tr className="border-b border-line">
                  <th className="px-3 py-2 text-left font-medium">Date</th>
                  <th className="px-3 py-2 text-left font-medium">Stock</th>
                  <th className="px-3 py-2 text-left font-medium">View</th>
                  <th className="px-3 py-2 text-right font-medium">Price then</th>
                  <th className="px-3 py-2 text-right font-medium">Since</th>
                  <th className="px-3 py-2 text-right font-medium">After 1M</th>
                  <th className="px-3 py-2 text-right font-medium">IHSG 1M</th>
                  <th className="px-3 py-2 text-right font-medium">Result</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.outcomes.map((o) => (
                  <tr key={o.id}>
                    <td className="px-3 py-2 text-xs text-muted">
                      {fmtDay(o.created_at)}
                    </td>
                    <td className="px-3 py-2">
                      <button
                        onClick={() =>
                          setOpen({
                            ticker: o.ticker,
                            name: o.name,
                            indices: [],
                            last_price: null,
                          })
                        }
                        className="font-semibold text-ink hover:text-accent"
                      >
                        {o.ticker}
                      </button>
                    </td>
                    <td className="px-3 py-2 text-xs">
                      <span
                        className={`rounded-xs px-1.5 py-px font-medium ${VIEW[o.view].tone}`}
                      >
                        {VIEW[o.view].label}
                      </span>{' '}
                      <span className="text-subtle">{o.confidence}</span>
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">
                      {o.price == null ? '—' : fmtPrice(o.price)}
                    </td>
                    <td className={`px-3 py-2 text-right tabular-nums ${tone(o.since)}`}>
                      {pct(o.since)}
                    </td>
                    <td
                      className={`px-3 py-2 text-right tabular-nums ${tone(o.after_1m)}`}
                    >
                      {pct(o.after_1m)}
                    </td>
                    <td
                      className={`px-3 py-2 text-right tabular-nums ${tone(o.index_1m)}`}
                    >
                      {pct(o.index_1m)}
                    </td>
                    <td className="px-3 py-2 text-right text-xs">
                      <Verdict o={o} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-2xs text-subtle">
            {data.how_to_read} AI views are a second opinion from Bursa&rsquo;s data, not
            financial advice.
          </p>
        </div>
      )}
      {open && (
        <Suspense fallback={null}>
          <StockDetailModal
            stock={open}
            initialTab="recommendation"
            onClose={() => setOpen(null)}
          />
        </Suspense>
      )}
    </main>
  )
}
