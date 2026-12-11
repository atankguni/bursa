import type { MacroDriver, MacroIndicator, MacroPoint } from '../../api'
import { fmtDay, fmtNum } from '../../lib/format'

type Shape = Pick<MacroIndicator, 'unit' | 'change_kind'> & {
  frequency?: MacroIndicator['frequency'] | undefined
}

/** The value with its unit: "146.4 USD/t", "18,385 IDR", "6.00%". */
export function fmtMacroValue(i: Shape, v: number): string {
  if (i.unit === '%') return `${fmtNum(v, 2)}%`
  if (i.unit === 'IDR') return `${fmtNum(v, 0)} IDR`
  return `${fmtNum(v, v < 20 ? 2 : 0, 2)} ${i.unit}`
}

/** A monthly value is the month's average: "Nov 2026"; others the day. */
export function fmtMacroDay(i: Shape, p: MacroPoint): string {
  if (i.frequency !== 'monthly') return fmtDay(p.day)
  return new Intl.DateTimeFormat('en-GB', {
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(`${p.day}T00:00:00Z`))
}

/** "+3.2%", or "+0.25 pt" for rates and inflation. */
export function fmtMacroChange(i: Shape, c: number | null | undefined): string {
  if (c == null) return '—'
  const sign = c > 0 ? '+' : ''
  return i.change_kind === 'points'
    ? `${sign}${fmtNum(c, 2)} pt`
    : `${sign}${fmtNum(c, 1)}%`
}

export const EFFECT: Record<MacroDriver['effect'], { label: string; tone: string }> = {
  tailwind: { label: 'Tailwind', tone: 'text-bull' },
  headwind: { label: 'Headwind', tone: 'text-bear' },
  flat: { label: 'Little change', tone: 'text-muted' },
  unknown: { label: 'No recent data', tone: 'text-subtle' },
}
