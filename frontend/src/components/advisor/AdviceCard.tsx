/**
 * The AI's second opinion on one stock: buy / hold / sell with reasons, risks,
 * what would change it and the facts it cites (rating, price, news, policy,
 * indicators, world events), each with its source and date.
 */
import { Link } from 'react-router-dom'
import { ExternalLink, RefreshCw, Sparkles } from 'lucide-react'
import type { Advice, AdvicePoint, AdviceSource } from '../../api'
import { errorMessage } from '../../api/client'
import { useAdvice, useAskAdvice } from '../../hooks'
import { fmtDay } from '../../lib/format'
import { ratingLabel } from '../../lib/ratings'
import { VIEW, VIEW_MEANING } from './views'

function SourceChips({ ids, byId }: { ids: string[]; byId: Map<string, AdviceSource> }) {
  return (
    <>
      {ids.map((id) => (
        <span
          key={id}
          title={byId.get(id)?.title}
          className="ml-1 rounded-xs bg-line/60 px-1 font-mono text-2xs text-muted"
        >
          {id}
        </span>
      ))}
    </>
  )
}

function Points({
  title,
  points,
  byId,
}: {
  title: string
  points: AdvicePoint[]
  byId: Map<string, AdviceSource>
}) {
  if (!points.length) return null
  return (
    <div>
      <h4 className="mb-0.5 text-2xs font-medium uppercase tracking-wide text-subtle">
        {title}
      </h4>
      <ul className="list-disc space-y-0.5 pl-4 text-xs text-ink">
        {points.map((p) => (
          <li key={p.text}>
            {p.text}
            <SourceChips ids={p.sources} byId={byId} />
          </li>
        ))}
      </ul>
    </div>
  )
}

function Body({ a }: { a: Advice }) {
  const byId = new Map(a.sources.map((s) => [s.id, s]))
  const v = VIEW[a.view]
  const meaning = VIEW_MEANING[a.position === 'held' ? 'held' : 'other'][a.view]
  const d = a.data_dates
  return (
    <div className="space-y-3 px-3 py-3">
      <div className="flex flex-wrap items-baseline gap-2">
        <span className={`rounded-xs px-2 py-0.5 text-sm font-semibold ${v.tone}`}>
          {v.label}
        </span>
        <span className="text-xs text-muted">
          {meaning} · {a.confidence} confidence
        </span>
        <span className="ml-auto text-2xs text-subtle">
          {fmtDay(a.created_at)} · {a.style === 'trader' ? 'short-term' : 'long-term'}
          {a.rating && <> · rating {ratingLabel(a.rating).toLowerCase()}</>}
        </span>
      </div>
      <p className="text-sm text-ink">{a.summary}</p>
      <Points title="Reasons" points={a.reasons} byId={byId} />
      <Points title="Risks" points={a.risks} byId={byId} />
      {!!a.would_change.length && (
        <div>
          <h4 className="mb-0.5 text-2xs font-medium uppercase tracking-wide text-subtle">
            What would change it
          </h4>
          <ul className="list-disc space-y-0.5 pl-4 text-xs text-ink">
            {a.would_change.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}
      <details className="text-xs">
        <summary className="cursor-pointer text-2xs font-medium uppercase tracking-wide text-subtle">
          Sources ({a.sources.length})
        </summary>
        <ul className="mt-1 space-y-1">
          {a.sources.map((s) => (
            <li key={s.id} className="flex gap-2">
              <span className="w-14 shrink-0 font-mono text-2xs text-muted">{s.id}</span>
              <span className="min-w-0">
                {s.url ? (
                  <a
                    href={s.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-ink hover:text-accent"
                  >
                    {s.title} <ExternalLink size={10} className="inline" aria-hidden />
                  </a>
                ) : (
                  <span className="text-ink">{s.title}</span>
                )}
                <span className="block text-2xs text-subtle">
                  {[s.publisher, s.day && fmtDay(s.day)].filter(Boolean).join(' · ')}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </details>
      <p className="text-2xs text-subtle">
        Data: prices {d.prices ? fmtDay(d.prices) : '—'}, news{' '}
        {d.news ? fmtDay(d.news) : 'none'}, indicators{' '}
        {d.macro ? fmtDay(d.macro) : 'none'}. {a.note}
      </p>
    </div>
  )
}

export default function AdviceCard({ ticker }: { ticker: string }) {
  const { data, isLoading } = useAdvice(ticker)
  const ask = useAskAdvice(ticker)
  const busy = ask.isPending
  return (
    <section className="mt-4">
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <h3 className="section-title">AI second opinion</h3>
        <Link to="/advice" className="text-2xs text-accent">
          Past views
        </Link>
      </div>
      <div className="surface overflow-hidden">
        {data ? (
          <Body a={data} />
        ) : (
          !isLoading && (
            <p className="px-3 py-3 text-xs text-muted">
              Buy, hold or sell, from the rating, price and risk, news, policy, economy
              indicators and world events Bursa has on {ticker}, with the sources. Uses
              one assistant question.
            </p>
          )
        )}
        <div className="flex flex-wrap items-center gap-2 border-t border-line px-3 py-2">
          <button
            onClick={() => ask.mutate(!!data)}
            disabled={busy}
            className="btn btn-secondary btn-sm"
          >
            {data ? <RefreshCw size={13} /> : <Sparkles size={13} />}
            {busy ? 'Thinking…' : data ? 'Ask again' : 'Get AI view'}
          </button>
          {data?.reused && (
            <span className="text-2xs text-subtle">
              Today&rsquo;s view (no question used)
            </span>
          )}
          {ask.isError && (
            <span role="alert" className="text-2xs text-bear">
              {errorMessage(ask.error, 'Couldn’t get a view. Try again later.')}
            </span>
          )}
        </div>
      </div>
    </section>
  )
}
