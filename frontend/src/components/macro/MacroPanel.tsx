/**
 * Economy and commodities on the Market page: each indicator's latest value and
 * date, its 1- and 3-month change, a year's line, and the stocks it tends to
 * move. A card opens the details; admins enter the BI rate and inflation there.
 */
import { lazy, Suspense, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ExternalLink, Globe2, Trash2 } from 'lucide-react'
import {
  deleteMacroValue,
  fetchStock,
  saveMacroValue,
  type MacroIndicator,
  type Stock,
} from '../../api'
import { errorMessage } from '../../api/client'
import { useMacro } from '../../hooks'
import { useAuth } from '../../lib/auth'
import { useToast } from '../../lib/toast'
import Modal from '../Modal'
import { SkeletonCard } from '../ui/Skeleton'
import { fmtMacroChange, fmtMacroDay, fmtMacroValue } from './format'
import Sparkline from './Sparkline'

// Lazy: the stock pop-up is large and only needed on a click.
const StockDetailModal = lazy(() => import('../StockDetailModal'))

function Status({ i }: { i: MacroIndicator }) {
  if (!i.last)
    return (
      <span className="text-2xs text-subtle">
        {i.manual ? 'Not entered yet' : 'No data yet'}
      </span>
    )
  return (
    <span className="text-2xs text-subtle">
      {fmtMacroDay(i, i.last)}
      {i.stale && (
        <span className="ml-1 rounded-xs bg-amber-500/15 px-1 font-medium text-amber-700 dark:text-amber-400">
          old
        </span>
      )}
    </span>
  )
}

function Card({ i, onOpen }: { i: MacroIndicator; onOpen: () => void }) {
  return (
    <button
      onClick={onOpen}
      className="surface flex flex-col gap-1 p-3 text-left transition hover:ring-1 hover:ring-line-strong"
    >
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-xs font-medium text-ink">{i.name}</span>
        <span className="hidden truncate text-2xs text-subtle sm:inline">
          {i.local_name}
        </span>
      </div>
      <div className="text-sm font-semibold tabular-nums text-ink">
        {i.last ? fmtMacroValue(i, i.last.value) : '—'}
      </div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-2 text-2xs tabular-nums">
        <Status i={i} />
        <span className="text-muted">
          1M {fmtMacroChange(i, i.change_1m)} · 3M {fmtMacroChange(i, i.change_3m)}
        </span>
      </div>
      <Sparkline
        values={i.history.map((p) => p.value)}
        step={i.frequency === 'event'}
        className="text-accent"
      />
      <ul className="mt-0.5 space-y-px text-2xs">
        {i.links.map((lk) => (
          <li key={lk.label} className="truncate text-muted" title={lk.why}>
            <span className={lk.sign > 0 ? 'text-bull' : 'text-bear'}>
              {lk.sign > 0 ? '▲' : '▼'}
            </span>{' '}
            {lk.label} <span className="text-subtle">({lk.tickers.length})</span>
          </li>
        ))}
      </ul>
    </button>
  )
}

const today = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

function ManualValues({ i }: { i: MacroIndicator }) {
  const qc = useQueryClient()
  const { toast } = useToast()
  const [day, setDay] = useState(today)
  const [value, setValue] = useState('')
  const done = () => void qc.invalidateQueries({ queryKey: ['macro'] })
  const save = useMutation({
    mutationFn: () => saveMacroValue(i.code, day, Number(value)),
    onSuccess: () => {
      setValue('')
      done()
      toast(`${i.name} saved`)
    },
    onError: (e) => toast(errorMessage(e, "Couldn't save the value."), 'error'),
  })
  const remove = useMutation({
    mutationFn: (d: string) => deleteMacroValue(i.code, d),
    onSuccess: done,
    onError: (e) => toast(errorMessage(e, "Couldn't delete the value."), 'error'),
  })
  const invalid = !day || value === '' || !Number.isFinite(Number(value))
  return (
    <section className="mt-4">
      <h3 className="section-title mb-1">Values (admins)</h3>
      <p className="mb-2 text-2xs text-subtle">
        Bank Indonesia's site refuses automated readers, so enter{' '}
        {i.code === 'bi_rate' ? 'each rate decision' : "each month's figure (YoY)"} from{' '}
        <a
          href={i.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="underline"
        >
          bi.go.id
        </a>
        {i.code === 'inflation' && ', dated the first of its month'}.
      </p>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (!invalid) save.mutate()
        }}
      >
        <label className="text-2xs text-muted">
          Date
          <input
            type="date"
            value={day}
            onChange={(e) => setDay(e.target.value)}
            className="input input-sm mt-0.5 block"
          />
        </label>
        <label className="text-2xs text-muted">
          Value, %
          <input
            type="number"
            step="0.01"
            inputMode="decimal"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            className="input input-sm mt-0.5 block w-28"
          />
        </label>
        <button
          type="submit"
          disabled={invalid || save.isPending}
          className="btn btn-primary btn-sm"
        >
          Save
        </button>
      </form>
      {i.history.length > 0 && (
        <ul className="mt-2 divide-y divide-line text-xs">
          {[...i.history].reverse().map((p) => (
            <li
              key={p.day}
              className="flex items-center justify-between py-1 tabular-nums"
            >
              <span className="text-muted">{fmtMacroDay(i, p)}</span>
              <span className="flex items-center gap-2">
                {fmtMacroValue(i, p.value)}
                <button
                  onClick={() => remove.mutate(p.day)}
                  aria-label={`Delete the value of ${p.day}`}
                  className="text-subtle hover:text-bear"
                >
                  <Trash2 size={12} />
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function Details({ i, onClose }: { i: MacroIndicator; onClose: () => void }) {
  const { isAdmin } = useAuth()
  const { toast } = useToast()
  const [stock, setStock] = useState<Stock | null>(null)
  const open = (ticker: string) => {
    fetchStock(ticker)
      .then(setStock)
      .catch((e: unknown) => toast(errorMessage(e, `Couldn't open ${ticker}.`), 'error'))
  }
  return (
    <Modal
      size="form"
      title={i.name}
      description={`${i.local_name}${i.note ? ` · ${i.note}` : ''}`}
      icon={<Globe2 size={18} />}
      onClose={onClose}
    >
      <div className="flex items-baseline justify-between">
        <span className="text-lg font-semibold tabular-nums text-ink">
          {i.last ? fmtMacroValue(i, i.last.value) : '—'}
        </span>
        <Status i={i} />
      </div>
      <div className="text-xs tabular-nums text-muted">
        1 month {fmtMacroChange(i, i.change_1m)} · 3 months{' '}
        {fmtMacroChange(i, i.change_3m)}
      </div>
      <Sparkline
        values={i.history.map((p) => p.value)}
        step={i.frequency === 'event'}
        height={64}
        className="mt-2 text-accent"
      />
      <a
        href={i.source_url}
        target="_blank"
        rel="noopener noreferrer"
        className="mt-1 inline-flex items-center gap-1 text-2xs text-subtle hover:underline"
      >
        {i.source_name} <ExternalLink size={10} />
      </a>

      <section className="mt-4 space-y-3">
        <h3 className="section-title">Stocks it moves</h3>
        {i.links.map((lk) => (
          <div key={lk.label}>
            <div className="text-xs font-medium text-ink">
              <span className={lk.sign > 0 ? 'text-bull' : 'text-bear'}>
                {lk.sign > 0 ? 'Rising helps' : 'Rising hurts'}
              </span>{' '}
              {lk.label.toLowerCase()}
            </div>
            <p className="text-2xs text-muted">{lk.why}</p>
            <div className="mt-1 flex flex-wrap gap-1">
              {lk.tickers.map((t) => (
                <button
                  key={t}
                  onClick={() => open(t)}
                  className="rounded-xs bg-panelalt px-1.5 py-0.5 text-2xs font-semibold text-ink ring-1 ring-line hover:ring-line-strong"
                >
                  {t}
                </button>
              ))}
            </div>
          </div>
        ))}
        <p className="text-2xs text-subtle">
          Fixed rules from how these businesses earn and spend, not a forecast.
        </p>
      </section>

      {i.manual && isAdmin && <ManualValues i={i} />}
      {stock && (
        <Suspense fallback={null}>
          <StockDetailModal stock={stock} onClose={() => setStock(null)} />
        </Suspense>
      )}
    </Modal>
  )
}

export default function MacroPanel() {
  const { data, isLoading } = useMacro()
  const [code, setCode] = useState<string | null>(null)
  const open = data?.find((i) => i.code === code)
  if (isLoading) return <SkeletonCard />
  if (!data?.length) return null
  return (
    <section>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="section-title">Economy and commodities</h3>
        <span className="text-2xs text-subtle">
          ▲ / ▼: stocks that tend to gain / lose when it rises
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 sm:gap-3 lg:grid-cols-3 xl:grid-cols-5">
        {data.map((i) => (
          <Card key={i.code} i={i} onOpen={() => setCode(i.code)} />
        ))}
      </div>
      <p className="mt-2 text-2xs text-subtle">
        Daily prices from Yahoo Finance; coal, nickel and tin are the World Bank's monthly
        averages; BI rate and inflation from Bank Indonesia, entered by an admin.
      </p>
      {open && <Details i={open} onClose={() => setCode(null)} />}
    </section>
  )
}
