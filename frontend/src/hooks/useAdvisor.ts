import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  askAdvice,
  fetchAdvice,
  fetchAdviceTrackRecord,
  fetchExposure,
  type ExposureScope,
} from '../api'
import { queryKeys } from './keys'

export const advisorKeys = {
  all: ['advisor'] as const,
  stock: (ticker: string) => ['advisor', 'stock', ticker] as const,
  record: ['advisor', 'record'] as const,
  exposure: (scope: ExposureScope) => ['advisor', 'exposure', scope] as const,
}

export const useAdvice = (ticker: string, enabled = true) =>
  useQuery({
    queryKey: advisorKeys.stock(ticker),
    queryFn: () => fetchAdvice(ticker),
    enabled,
  })

/** Ask the AI; the answer replaces the stored view and the track record refreshes. */
export function useAskAdvice(ticker: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (fresh: boolean) => askAdvice(ticker, fresh),
    onSuccess: (advice) => {
      qc.setQueryData(advisorKeys.stock(ticker), advice)
      void qc.invalidateQueries({ queryKey: advisorKeys.record })
      void qc.invalidateQueries({ queryKey: queryKeys.assistantStatus })
    },
  })
}

export const useAdviceTrackRecord = () =>
  useQuery({ queryKey: advisorKeys.record, queryFn: fetchAdviceTrackRecord })

export const useExposure = (scope: ExposureScope, enabled = true) =>
  useQuery({
    queryKey: advisorKeys.exposure(scope),
    queryFn: () => fetchExposure(scope),
    staleTime: 5 * 60_000,
    enabled,
  })
