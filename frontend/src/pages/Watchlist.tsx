import { useMemo, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ArrowDownRight, ArrowUpRight, Info, RefreshCw, Star, Trash2 } from 'lucide-react'
import { refreshWatchlist, removeFromWatchlist, type WatchlistItem } from '../api'
import { useWatchlist } from '../hooks'
import { useAuth } from '../lib/auth'
import { useSettings } from '../lib/settings'
import { fmtCompact, fmtPct, fmtPercent, fmtPrice, fmtRatio } from '../lib/format'
import BoardBadge from '../components/BoardBadge'
import TickerName from '../components/TickerName'
import StockDetailModal from '../components/StockDetailModal'
import ExposurePanel from '../components/advisor/ExposurePanel'
import SignalBadge from '../components/SignalBadge'
import SortHeader, { type SortState } from '../components/SortHeader'
import EmptyState from '../components/ui/EmptyState'
import PriceFlash from '../components/ui/PriceFlash'
import { SkeletonRows } from '../components/ui/Skeleton'
import { useToast } from '../lib/toast'
import { isSortOf, useStoredState } from '../lib/storedState'

// Value each sortable column sorts by (null = missing data, always listed last).
const SORT_VALUE = {
  ticker: (it: WatchlistItem) => it.ticker,
  name: (it: WatchlistItem) => it.name,
  signal: (it: WatchlistItem) => it.recommendation?.score ?? null,
  price: (it: WatchlistItem) => it.last_price,
  change: (it: WatchlistItem) => it.change_percent,
  shares: (it: WatchlistItem) => it.fundamental?.total_shares ?? null,
  marketCap: (it: WatchlistItem) => it.metrics.market_cap,
  revenue: (it: WatchlistItem) => it.fundamental?.revenue ?? null,
  netIncome: (it: WatchlistItem) => it.fundamental?.net_income ?? null,
  assets: (it: WatchlistItem) => it.fundamental?.total_assets ?? null,
  liabilities: (it: WatchlistItem) => it.fundamental?.total_liabilities ?? null,
  equity: (it: WatchlistItem) => it.fundamental?.equity ?? null,
  pbv: (it: WatchlistItem) => it.metrics.pbv,
  roe: (it: WatchlistItem) => it.metrics.roe,
} satisfies Record<string, (it: WatchlistItem) => string | number | null>

type SortKey = keyof typeof SORT_VALUE
const TEXT_KEYS: SortKey[] = ['ticker', 'name']
const DEFAULT_SORT: SortState<SortKey> = { key: 'ticker', dir: 'asc' }
const SORT_KEYS = Object.keys(SORT_VALUE).filter((k): k is SortKey => k in SORT_VALUE)
const isSort = isSortOf(SORT_KEYS)

function sortItems(items: WatchlistItem[], { key, dir }: SortState<SortKey>) {
  const value = SORT_VALUE[key]
  const sign = dir === 'asc' ? 1 : -1
  return [...items].sort((a, b) => {
    const va = value(a)
    const vb = value(b)
    if (va == null || vb == null) {
      if (va == null && vb == null) return a.ticker.localeCompare(b.ticker)
      return va == null ? 1 : -1 // missing values last in either direction
    }
    const cmp =
      typeof va === 'string' && typeof vb === 'string'
        ? va.localeCompare(vb, undefined, { sensitivity: 'base' })
        : Number(va) - Number(vb)
    return cmp * sign || a.ticker.localeCompare(b.ticker)
  })
}

export default function Watchlist() {
  const [selected, setSelected] = useState<WatchlistItem | null>(null)
  const queryClient = useQueryClient()
  const { settings } = useSettings()
  const { isAdmin } = useAuth() // on-demand refresh calls the data provider
  const show = (key: string) => !settings.hiddenColumns.watchlist.includes(key)

  const { data: items = [], isLoading, isFetching } = useWatchlist({ poll: true })

  const [sort, setSort] = useStoredState('watchlist.sort', DEFAULT_SORT, isSort)
  const { deleteWithUndo, isDeleting } = useToast()
  const sorted = useMemo(
    () => sortItems(items, sort).filter((it) => !isDeleting(`watch:${it.ticker}`)),
    [items, sort, isDeleting],
  )
  // Same column flips direction; a new column starts A→Z for text, high→low for numbers.
  const onSort = (key: SortKey) =>
    setSort((s) =>
      s.key === key
        ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' }
        : { key, dir: TEXT_KEYS.includes(key) ? 'asc' : 'desc' },
    )
  const sortProps = { sort, onSort }

  const remove = (ticker: string) =>
    deleteWithUndo({
      key: `watch:${ticker}`,
      label: ticker,
      message: `${ticker} removed from watchlist`,
      commit: () => removeFromWatchlist(ticker),
      onDone: () => queryClient.invalidateQueries({ queryKey: ['watchlist'] }),
    })

  const refresh = useMutation({
    mutationFn: refreshWatchlist,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['watchlist'] }),
  })

  const colCount = 15 - settings.hiddenColumns.watchlist.length

  return (
    <main className="page">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3 lg:mb-6">
        <div>
          <h2 className="page-title">Watchlist</h2>
          <p className="page-sub">
            Fundamentals are yearly (IDR) · PBV &amp; RoE vs latest price
          </p>
        </div>
        {isAdmin && (
          <button
            onClick={() => refresh.mutate()}
            disabled={refresh.isPending || items.length === 0}
            className="inline-flex items-center gap-1.5 rounded-sm px-2.5 py-1 text-xs font-medium text-muted ring-1 ring-line-strong transition hover:bg-panelalt hover:text-ink disabled:opacity-50"
          >
            <RefreshCw
              size={13}
              className={refresh.isPending || isFetching ? 'animate-spin' : ''}
            />
            {refresh.isPending ? 'Refreshing…' : 'Refresh fundamentals'}
          </button>
        )}
      </div>

      {refresh.isSuccess && (
        <div className="mb-3 flex items-center gap-1.5 rounded-sm bg-accent/10 px-3 py-2 text-2xs text-accent ring-1 ring-accent/20">
          <Info size={13} /> Updated {refresh.data.tickers} tickers ({refresh.data.rows}{' '}
          rows).
        </div>
      )}

      <div className="surface overflow-hidden">
        <div className="table-scroll relative overflow-x-auto">
          <table className="w-full whitespace-nowrap text-left text-xs">
            <thead className="table-head">
              <tr>
                <SortHeader sortKey="ticker" {...sortProps}>
                  Ticker
                </SortHeader>
                {show('name') && (
                  <SortHeader
                    sortKey="name"
                    {...sortProps}
                    className="hidden md:table-cell"
                  >
                    Name
                  </SortHeader>
                )}
                {show('signal') && (
                  <SortHeader sortKey="signal" {...sortProps}>
                    Signal
                  </SortHeader>
                )}
                <SortHeader sortKey="price" align="right" {...sortProps}>
                  Price
                </SortHeader>
                <SortHeader sortKey="change" align="right" {...sortProps}>
                  Chg %
                </SortHeader>
                {show('shares') && (
                  <SortHeader sortKey="shares" align="right" {...sortProps}>
                    Shares
                  </SortHeader>
                )}
                {show('marketCap') && (
                  <SortHeader sortKey="marketCap" align="right" {...sortProps}>
                    Market Cap
                  </SortHeader>
                )}
                {show('revenue') && (
                  <SortHeader sortKey="revenue" align="right" {...sortProps}>
                    Revenue
                  </SortHeader>
                )}
                {show('netIncome') && (
                  <SortHeader sortKey="netIncome" align="right" {...sortProps}>
                    Net Income
                  </SortHeader>
                )}
                {show('assets') && (
                  <SortHeader sortKey="assets" align="right" {...sortProps}>
                    Assets
                  </SortHeader>
                )}
                {show('liabilities') && (
                  <SortHeader sortKey="liabilities" align="right" {...sortProps}>
                    Liabilities
                  </SortHeader>
                )}
                {show('equity') && (
                  <SortHeader sortKey="equity" align="right" {...sortProps}>
                    Equity
                  </SortHeader>
                )}
                {show('pbv') && (
                  <SortHeader
                    sortKey="pbv"
                    align="right"
                    className="text-ink"
                    {...sortProps}
                  >
                    PBV
                  </SortHeader>
                )}
                {show('roe') && (
                  <SortHeader
                    sortKey="roe"
                    align="right"
                    className="text-ink"
                    {...sortProps}
                  >
                    RoE
                  </SortHeader>
                )}
                <th scope="col" className="px-4 py-2.5 text-center" />
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {isLoading && (
                <tr>
                  <td colSpan={colCount}>
                    <SkeletonRows rows={8} />
                  </td>
                </tr>
              )}
              {!isLoading && items.length === 0 && (
                <tr>
                  <td colSpan={colCount}>
                    <EmptyState icon={Star} title="Your watchlist is empty">
                      Tap the star on any stock (Home, Browse or a stock&apos;s detail) to
                      follow it here with its fundamentals.
                    </EmptyState>
                  </td>
                </tr>
              )}
              {sorted.map((it) => {
                const f = it.fundamental
                const m = it.metrics
                const chgTone = !settings.colorizeChanges
                  ? 'text-muted'
                  : it.change_percent == null
                    ? 'text-muted'
                    : it.change_percent >= 0
                      ? 'text-bull'
                      : 'text-bear'
                return (
                  <tr
                    key={it.ticker}
                    onClick={() => setSelected(it)}
                    className="cursor-pointer bg-panel transition-colors hover:bg-panelalt/60"
                  >
                    <td className="px-4 py-2 font-semibold tracking-tight">
                      <span className="inline-flex items-center gap-1.5">
                        {it.ticker}
                        <BoardBadge board={it.board} compact />
                        {f?.financial_currency && f.financial_currency !== 'IDR' && (
                          <span
                            title={`Reported in ${f.financial_currency}, converted to IDR`}
                            className="rounded-xs bg-panelalt px-1 py-0.5 text-2xs font-normal text-muted"
                          >
                            {f.financial_currency}
                          </span>
                        )}
                      </span>
                      {show('name') && <TickerName name={it.name} />}
                    </td>
                    {show('name') && (
                      <td className="hidden px-4 py-2 text-muted md:table-cell">
                        {it.name}
                      </td>
                    )}
                    {show('signal') && (
                      <td className="px-4 py-2">
                        <SignalBadge rec={it.recommendation} />
                      </td>
                    )}
                    <td className="px-4 py-2 text-right font-semibold">
                      <PriceFlash value={it.last_price}>
                        {fmtPrice(it.last_price)}
                      </PriceFlash>
                    </td>
                    <td className={`px-4 py-2 text-right font-medium ${chgTone}`}>
                      <span className="inline-flex items-center justify-end gap-0.5">
                        {it.change_percent != null &&
                          (it.change_percent >= 0 ? (
                            <ArrowUpRight size={12} aria-hidden />
                          ) : (
                            <ArrowDownRight size={12} aria-hidden />
                          ))}
                        {fmtPct(it.change_percent)}
                      </span>
                    </td>
                    {show('shares') && (
                      <td className="px-4 py-2 text-right text-subtle">
                        {fmtCompact(f?.total_shares)}
                      </td>
                    )}
                    {show('marketCap') && (
                      <td className="px-4 py-2 text-right text-muted">
                        {fmtCompact(m.market_cap)}
                      </td>
                    )}
                    {show('revenue') && (
                      <td className="px-4 py-2 text-right text-subtle">
                        {fmtCompact(f?.revenue)}
                      </td>
                    )}
                    {show('netIncome') && (
                      <td className="px-4 py-2 text-right text-subtle">
                        {fmtCompact(f?.net_income)}
                      </td>
                    )}
                    {show('assets') && (
                      <td className="px-4 py-2 text-right text-subtle">
                        {fmtCompact(f?.total_assets)}
                      </td>
                    )}
                    {show('liabilities') && (
                      <td className="px-4 py-2 text-right text-subtle">
                        {fmtCompact(f?.total_liabilities)}
                      </td>
                    )}
                    {show('equity') && (
                      <td className="px-4 py-2 text-right text-subtle">
                        {fmtCompact(f?.equity)}
                      </td>
                    )}
                    {show('pbv') && (
                      <td className="px-4 py-2 text-right font-semibold text-ink">
                        {fmtRatio(m.pbv)}
                      </td>
                    )}
                    {show('roe') && (
                      <td className="px-4 py-2 text-right font-semibold text-ink">
                        {fmtPercent(m.roe)}
                      </td>
                    )}
                    <td className="px-4 py-2">
                      <button
                        onClick={(e) => {
                          e.stopPropagation()
                          remove(it.ticker)
                        }}
                        title="Remove from watchlist"
                        className="mx-auto flex items-center justify-center rounded-sm p-2 text-muted transition hover:bg-bear/15 hover:text-bear"
                      >
                        <Trash2 size={14} />
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      <p className="mt-3 text-2xs text-subtle">
        Figures are normalized to IDR (foreign-currency filers converted). PBV = market
        cap ÷ book value. RoE = net income ÷ equity.
      </p>

      {items.length > 0 && (
        <div className="mt-6">
          <ExposurePanel scope="watchlist" title="Ideas: rating and news line up" ideas />
        </div>
      )}

      {selected && (
        <StockDetailModal stock={selected} onClose={() => setSelected(null)} />
      )}
    </main>
  )
}
