/**
 * Government policy and regulation in the news, newest first and grouped by
 * month: filter by the part of the market it touches (theme) and the kind of
 * policy. Tags are keyword rules (backend news/policy.py).
 */
import { useState } from 'react'
import type { NewsItem, NewsPolicyKind } from '../../api'
import { useNews, useNewsThemes } from '../../hooks'
import { fmtNum } from '../../lib/format'
import Pagination from '../Pagination'
import NewsList, { POLICY_KIND_LABELS } from './NewsList'

const PAGE = 50
const KINDS = Object.keys(POLICY_KIND_LABELS).filter(
  (k): k is NewsPolicyKind => k in POLICY_KIND_LABELS,
)

const monthOf = (iso: string) =>
  new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric' }).format(
    new Date(iso),
  )

function byMonth(items: NewsItem[]): [string, NewsItem[]][] {
  const groups = new Map<string, NewsItem[]>()
  for (const item of items) {
    const key = monthOf(item.published_at)
    groups.set(key, [...(groups.get(key) ?? []), item])
  }
  return [...groups]
}

export default function PolicyTimeline() {
  const themes = useNewsThemes().data ?? []
  const [theme, setTheme] = useState('')
  const [kind, setKind] = useState('')
  const [page, setPage] = useState(0)
  const picked = themes.find((t) => t.code === theme)
  const { data, isLoading } = useNews({
    policy: true,
    theme: picked?.code,
    policy_kind: KINDS.find((k) => k === kind),
    limit: PAGE,
    offset: page * PAGE,
  })
  const groups = byMonth(data?.items ?? [])

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <select
          value={theme}
          onChange={(e) => {
            setTheme(e.target.value)
            setPage(0)
          }}
          aria-label="Part of the market"
          className="input input-sm w-auto"
        >
          <option value="">All of the market</option>
          {themes.map((t) => (
            <option key={t.code} value={t.code}>
              {t.label} ({fmtNum(t.tickers.length)})
            </option>
          ))}
        </select>
        <select
          value={kind}
          onChange={(e) => {
            setKind(e.target.value)
            setPage(0)
          }}
          aria-label="Kind of policy"
          className="input input-sm w-auto"
        >
          <option value="">All kinds of policy</option>
          {KINDS.map((k) => (
            <option key={k} value={k}>
              {POLICY_KIND_LABELS[k]}
            </option>
          ))}
        </select>
        {picked && (
          <span className="text-2xs text-subtle">
            {picked.tickers.slice(0, 12).join(', ')}
            {picked.tickers.length > 12 && ` and ${picked.tickers.length - 12} more`}
          </span>
        )}
      </div>
      {isLoading || groups.length === 0 ? (
        <section className="surface overflow-hidden">
          <NewsList
            items={[]}
            isLoading={isLoading}
            empty="No policy headlines for this choice in the last few months."
          />
        </section>
      ) : (
        <div className="space-y-4">
          {groups.map(([month, items]) => (
            <section key={month}>
              <h3 className="section-title mb-1">{month}</h3>
              <div className="surface overflow-hidden">
                <NewsList items={items} isLoading={false} empty="" />
              </div>
            </section>
          ))}
        </div>
      )}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-2xs text-subtle">
        <span>
          Tagged by keyword rules from the headline and summary; Explain asks the AI what
          changed, when it starts and who gains or loses.
        </span>
        {data && data.total > PAGE && (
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
