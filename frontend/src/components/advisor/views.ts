import type { AdviceView } from '../../api'

export const VIEW: Record<AdviceView, { label: string; tone: string }> = {
  buy: { label: 'Buy', tone: 'bg-bull/15 text-bull' },
  hold: { label: 'Hold', tone: 'bg-muted/15 text-ink' },
  sell: { label: 'Sell', tone: 'bg-bear/15 text-bear' },
}

/** What the view means for this user (the AI is told the same). */
export const VIEW_MEANING: Record<'held' | 'other', Record<AdviceView, string>> = {
  held: { buy: 'add to it', hold: 'keep it', sell: 'reduce or exit' },
  other: { buy: 'worth buying now', hold: 'wait and watch', sell: 'avoid' },
}
