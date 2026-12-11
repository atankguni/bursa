// The AI advisor: a second opinion on one stock from Bursa's facts, past views
// and what the price did after, and the exposure check (no AI).
import { api } from './client'
import type { Advice, AdviceTrackRecord, Exposure, ExposureScope } from './types'

/** The latest view of this stock, if any (no AI call). */
export async function fetchAdvice(ticker: string): Promise<Advice | null> {
  const { data } = await api.get<Advice | null>(
    `/api/advisor/stocks/${encodeURIComponent(ticker)}`,
  )
  return data
}

/** Ask the AI (one assistant question). Today's view comes back unless `fresh`. */
export async function askAdvice(ticker: string, fresh = false): Promise<Advice> {
  const { data } = await api.post<Advice>(
    `/api/advisor/stocks/${encodeURIComponent(ticker)}`,
    null,
    { params: { fresh } },
  )
  return data
}

export async function fetchAdviceTrackRecord(): Promise<AdviceTrackRecord> {
  const { data } = await api.get<AdviceTrackRecord>('/api/advisor/track-record')
  return data
}

export async function fetchExposure(scope: ExposureScope): Promise<Exposure> {
  const { data } = await api.get<Exposure>('/api/advisor/exposure', { params: { scope } })
  return data
}
