import { useQuery } from '@tanstack/react-query'
import { fetchMacro, fetchStockDrivers } from '../api'

export const macroKeys = {
  all: ['macro'] as const,
  stock: (ticker: string) => ['macro', 'stock', ticker] as const,
}

/** The indicators change twice a day at most: no need to refetch often. */
export const useMacro = () =>
  useQuery({ queryKey: macroKeys.all, queryFn: fetchMacro, staleTime: 10 * 60_000 })

export const useStockDrivers = (ticker: string, enabled = true) =>
  useQuery({
    queryKey: macroKeys.stock(ticker),
    queryFn: () => fetchStockDrivers(ticker),
    staleTime: 10 * 60_000,
    enabled,
  })
