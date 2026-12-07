/**
 * "What moves this stock": the indicators linked to it (fixed rules from how the
 * business earns and spends) and whether their last month helped or hurt.
 */
import { useStockDrivers } from '../../hooks'
import { EFFECT, fmtMacroChange, fmtMacroDay } from './format'

export default function StockDrivers({ ticker }: { ticker: string }) {
  const { data } = useStockDrivers(ticker)
  if (!data?.length) return null
  return (
    <section className="mt-4">
      <h3 className="section-title mb-1">What moves this stock</h3>
      <div className="surface divide-y divide-line">
        {data.map((d) => {
          const e = EFFECT[d.effect]
          return (
            <div
              key={`${d.code}-${d.label}`}
              className="flex items-start gap-3 px-3 py-2"
            >
              <div className="min-w-0 flex-1">
                <div className="text-xs font-medium text-ink">
                  {d.name}
                  <span className="font-normal text-subtle">
                    {' '}
                    · {d.sign > 0 ? 'rising helps' : 'rising hurts'}{' '}
                    {d.label.toLowerCase()}
                  </span>
                </div>
                <p className="text-2xs text-muted">{d.why}</p>
              </div>
              <div className="shrink-0 text-right">
                <div className="text-xs tabular-nums text-ink">
                  {fmtMacroChange(d, d.change_1m)}
                  <span className="ml-1 text-2xs text-subtle">1M</span>
                </div>
                <div className={`text-2xs font-medium ${e.tone}`}>
                  {d.stale && d.last ? 'Old data' : e.label}
                </div>
                {d.last && (
                  <div className="text-2xs text-subtle">{fmtMacroDay(d, d.last)}</div>
                )}
              </div>
            </div>
          )
        })}
      </div>
      <p className="mt-1 text-2xs text-subtle">
        Change over the month before the latest value. Fixed links, not a forecast; the
        signal above doesn't use them yet.
      </p>
    </section>
  )
}
