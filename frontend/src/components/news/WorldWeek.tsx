/**
 * "World this week": the big global events in the news, the indicators each one
 * usually moves and how they actually moved, the stocks exposed through those
 * indicators, and which of yours are among them. Events reach IDX stocks only
 * through these indicators (fixed links), never directly.
 */
import { useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, Globe2 } from 'lucide-react'
import type { WorldEventInfo } from '../../api'
import { useWorldWeek } from '../../hooks'
import { fmtNum } from '../../lib/format'
import { EFFECT, fmtMacroChange } from '../macro/format'
import EmptyState from '../ui/EmptyState'
import { SkeletonRows } from '../ui/Skeleton'
import NewsList from './NewsList'

const SPANS = [7, 14, 30]
const USUALLY = {
  up: { icon: ArrowUp, label: 'usually up' },
  down: { icon: ArrowDown, label: 'usually down' },
  either: { icon: ArrowUpDown, label: 'either way' },
} as const

function Event({ e }: { e: WorldEventInfo }) {
  return (
    <section className="surface overflow-hidden">
      <header className="flex items-baseline justify-between border-b border-line px-4 py-2">
        <h3 className="text-sm font-semibold text-ink">{e.label}</h3>
        <span className="text-2xs text-subtle">
          {fmtNum(e.count)} headline{e.count === 1 ? '' : 's'}
        </span>
      </header>
      <div className="grid gap-4 px-4 py-3 lg:grid-cols-3">
        <div>
          <h4 className="mb-1 text-2xs font-medium uppercase tracking-wide text-subtle">
            What it moves
          </h4>
          <ul className="space-y-1.5 text-xs">
            {e.indicators.map((i) => {
              const u = USUALLY[i.usually]
              return (
                <li key={i.code} title={i.why}>
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="font-medium text-ink">
                      {i.name}{' '}
                      <span className="inline-flex items-center gap-0.5 text-2xs font-normal text-subtle">
                        <u.icon size={10} aria-hidden /> {u.label}
                      </span>
                    </span>
                    <span className="tabular-nums text-ink">
                      {i.change == null ? 'no data' : fmtMacroChange(i, i.change)}
                      <span className="ml-1 text-2xs text-subtle">{i.span}</span>
                      {i.stale && i.change != null && (
                        <span className="ml-1 text-2xs text-amber-600">old</span>
                      )}
                    </span>
                  </div>
                  <p className="text-2xs text-muted">{i.why}</p>
                </li>
              )
            })}
          </ul>
        </div>
        <div>
          <h4 className="mb-1 text-2xs font-medium uppercase tracking-wide text-subtle">
            Stocks exposed
          </h4>
          <ul className="space-y-0.5 text-xs">
            {e.sectors.map((s) => (
              <li key={`${s.indicator}-${s.label}`} className="text-muted">
                <span className={s.sign > 0 ? 'text-bull' : 'text-bear'}>
                  {s.sign > 0 ? '▲' : '▼'}
                </span>{' '}
                {s.label} <span className="text-subtle">({s.tickers.length})</span>
                <span className="text-2xs text-subtle">
                  {' '}
                  · when{' '}
                  {e.indicators.find((i) => i.code === s.indicator)?.name ??
                    s.indicator}{' '}
                  rises
                </span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h4 className="mb-1 text-2xs font-medium uppercase tracking-wide text-subtle">
            Your stocks
          </h4>
          {e.mine.length === 0 ? (
            <p className="text-2xs text-subtle">None of your holdings or watchlist.</p>
          ) : (
            <ul className="space-y-0.5 text-xs">
              {e.mine.map((m) => (
                <li
                  key={`${m.ticker}-${m.indicator}`}
                  className="flex justify-between gap-2"
                >
                  <span>
                    <span className="font-semibold text-ink">{m.ticker}</span>{' '}
                    <span className="text-2xs text-subtle">
                      {m.label.toLowerCase()} ·{' '}
                      {e.indicators.find((i) => i.code === m.indicator)?.name}
                    </span>
                  </span>
                  <span className={`text-2xs font-medium ${EFFECT[m.effect].tone}`}>
                    {EFFECT[m.effect].label}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      <div className="border-t border-line">
        <NewsList items={e.headlines} isLoading={false} empty="" />
      </div>
    </section>
  )
}

export default function WorldWeek() {
  const [days, setDays] = useState(7)
  const { data, isLoading } = useWorldWeek(days)
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <div role="radiogroup" aria-label="Period" className="segmented">
          {SPANS.map((d) => (
            <button
              key={d}
              role="radio"
              aria-checked={days === d}
              onClick={() => setDays(d)}
              className="segment"
            >
              {d === 7 ? 'This week' : `${d} days`}
            </button>
          ))}
        </div>
        <span className="text-2xs text-subtle">
          From BBC, Al Jazeera, CNBC and the Indonesian feeds; world news is kept only for
          these events.
        </span>
      </div>
      {isLoading ? (
        <SkeletonRows rows={4} />
      ) : !data?.events.length ? (
        <EmptyState icon={Globe2} title="Quiet">
          No big global events in the news in the last {days} days.
        </EmptyState>
      ) : (
        <div className="space-y-4">
          {data.events.map((e) => (
            <Event key={e.kind} e={e} />
          ))}
        </div>
      )}
      <p className="mt-3 text-2xs text-subtle">
        Events reach IDX stocks only through these indicators and their fixed links
        (Market → Economy and commodities). &ldquo;Usually&rdquo; is the common direction;
        the number is what actually happened. Context, not a forecast.
      </p>
    </>
  )
}
