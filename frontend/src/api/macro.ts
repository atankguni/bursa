// Economy indicators: commodities, the rupiah, BI rate and inflation, and the
// stocks each one moves (links set in the backend, macro/indicators.py).
import { api } from './client'
import type { MacroCode, MacroDriver, MacroIndicator } from './types'

export async function fetchMacro(): Promise<MacroIndicator[]> {
  const { data } = await api.get<MacroIndicator[]>('/api/macro')
  return data
}

/** What moves one stock: its linked indicators and what the last month meant. */
export async function fetchStockDrivers(ticker: string): Promise<MacroDriver[]> {
  const { data } = await api.get<MacroDriver[]>(
    `/api/macro/stocks/${encodeURIComponent(ticker)}`,
  )
  return data
}

/** Admins: enter or correct the BI rate or inflation on a date (YYYY-MM-DD). */
export async function saveMacroValue(code: MacroCode, day: string, value: number) {
  await api.put(`/api/macro/${code}/points/${day}`, { value })
}

export async function deleteMacroValue(code: MacroCode, day: string) {
  await api.delete(`/api/macro/${code}/points/${day}`)
}
