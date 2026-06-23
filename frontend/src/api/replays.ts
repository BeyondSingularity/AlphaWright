import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'
import type { MetricsOut } from './types'


export interface ReplayParams {
  capital: number
  aggressiveness: number
  cap: number | null
  tariff: 'investor' | 'trader' | 'premium'
}

export const DEFAULT_REPLAY_PARAMS: ReplayParams = {
  capital: 1_000_000,
  aggressiveness: 1.0,
  cap: 0.1,
  tariff: 'investor',
}

export interface ReplayRequest {
  alpha_id: number 
  name?: string | null
  universe: string | string[]
  start: string 
  end: string
  params: ReplayParams
}

export interface ReplayHistory {
  timestamps: string[]
  tickers: string[]
  equity: (number | null)[]
  values: (number | null)[][] 
  cash: (number | null)[]
  costs: (number | null)[]
  lots: number[][] 
}

export interface ReplaySummary {
  id: number
  alpha_id: number | null
  name: string | null
  formula: string
  universe: string | string[]
  period_start: string
  period_end: string
  params: ReplayParams
  metrics: MetricsOut
  ai_summary: Record<string, string>
  created_at: string
}

export interface ReplayDetail extends ReplaySummary {
  history: ReplayHistory
}

export function runReplay(req: ReplayRequest): Promise<ReplaySummary> {
  return apiRequest<ReplaySummary>('/replays', { method: 'POST', json: req })
}

export function listReplays(): Promise<ReplaySummary[]> {
  return apiRequest<ReplaySummary[]>('/replays')
}

export function getReplay(id: number): Promise<ReplayDetail> {
  return apiRequest<ReplayDetail>(`/replays/${id}`)
}

export function deleteReplay(id: number): Promise<void> {
  return apiRequest<void>(`/replays/${id}`, { method: 'DELETE' })
}

export function summarizeReplay(
  id: number,
  lang: string,
): Promise<{ lang: string; summary: string }> {
  return apiRequest(`/replays/${id}/summary?lang=${lang}`, { method: 'POST' })
}

export function useReplays() {
  return useQuery({ queryKey: ['replays'], queryFn: listReplays })
}

export function useReplay(id: number | null) {
  return useQuery({
    queryKey: ['replay', id],
    queryFn: () => getReplay(id as number),
    enabled: id !== null,
    retry: false,
  })
}

export function useRunReplay() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: runReplay,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['replays'] }),
  })
}

export function useDeleteReplay() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteReplay,
    onSuccess: (_result, id) => {
      queryClient.removeQueries({ queryKey: ['replay', id] })
      void queryClient.invalidateQueries({ queryKey: ['replays'] })
    },
  })
}

export function useSummarizeReplay() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, lang }: { id: number; lang: string }) => summarizeReplay(id, lang),
    onSuccess: (result, { id }) => {
      queryClient.setQueryData<ReplayDetail>(['replay', id], (old) =>
        old ? { ...old, ai_summary: { ...old.ai_summary, [result.lang]: result.summary } } : old,
      )
    },
  })
}
