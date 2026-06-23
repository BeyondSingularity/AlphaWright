import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'
import type { MetricsOut } from './types'



export interface BacktestParams {
  capital: number
  aggressiveness: number
  cap: number | null
  adv_window: number
  cost_model: 'proportional' | 'sqrt_impact'
  tariff: 'investor' | 'trader' | 'premium'
  slippage_rate: number
  impact_coef: number | null
}

export const DEFAULT_PARAMS: BacktestParams = {
  capital: 1_000_000,
  aggressiveness: 1.0,
  cap: 0.1,
  adv_window: 20,
  cost_model: 'proportional',
  tariff: 'investor',
  slippage_rate: 0,
  impact_coef: null,
}

export interface BacktestRequest {
  alpha_id?: number | null
  formula?: string | null
  name?: string | null
  universe: string | string[]
  start: string // YYYY-MM-DD
  end: string
  params: BacktestParams
}

export interface BacktestHistory {
  timestamps: string[]
  tickers: string[]
  equity: (number | null)[]
  costs: (number | null)[]
  weights: (number | null)[][]
  trades: (number | null)[][]
}

export interface BacktestSummary {
  id: number
  alpha_id: number | null
  name: string | null
  formula: string
  universe: string | string[]
  period_start: string
  period_end: string
  params: BacktestParams
  metrics: MetricsOut
  ai_summary: Record<string, string>
  created_at: string
}

export interface BacktestDetail extends BacktestSummary {
  history: BacktestHistory
}

export function runBacktest(req: BacktestRequest): Promise<BacktestSummary> {
  return apiRequest<BacktestSummary>('/backtests', { method: 'POST', json: req })
}

export function listBacktests(): Promise<BacktestSummary[]> {
  return apiRequest<BacktestSummary[]>('/backtests')
}

export function getBacktest(id: number): Promise<BacktestDetail> {
  return apiRequest<BacktestDetail>(`/backtests/${id}`)
}

export function deleteBacktest(id: number): Promise<void> {
  return apiRequest<void>(`/backtests/${id}`, { method: 'DELETE' })
}

export function summarizeBacktest(
  id: number,
  lang: string,
): Promise<{ lang: string; summary: string }> {
  return apiRequest(`/backtests/${id}/summary?lang=${lang}`, { method: 'POST' })
}

export function useBacktests() {
  return useQuery({ queryKey: ['backtests'], queryFn: listBacktests })
}

export function useBacktest(id: number | null) {
  return useQuery({
    queryKey: ['backtest', id],
    queryFn: () => getBacktest(id as number),
    enabled: id !== null,
    retry: false,
  })
}

export function useRunBacktest() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: runBacktest,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['backtests'] }),
  })
}

export function useDeleteBacktest() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteBacktest,
    onSuccess: (_result, id) => {
      queryClient.removeQueries({ queryKey: ['backtest', id] })
      void queryClient.invalidateQueries({ queryKey: ['backtests'] })
    },
  })
}

export function useSummarizeBacktest() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, lang }: { id: number; lang: string }) => summarizeBacktest(id, lang),
    onSuccess: (result, { id }) => {
      queryClient.setQueryData<BacktestDetail>(['backtest', id], (old) =>
        old ? { ...old, ai_summary: { ...old.ai_summary, [result.lang]: result.summary } } : old,
      )
    },
  })
}
