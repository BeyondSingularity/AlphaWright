import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'


export interface ForwardParams {
  capital: number
  aggressiveness: number
  cap: number | null
}

export const DEFAULT_FORWARD_PARAMS: ForwardParams = {
  capital: 1_000_000,
  aggressiveness: 1.0,
  cap: 0.1,
}

export interface ForwardStartRequest {
  alpha_id: number 
  name?: string | null
  universe: string | string[]
  params: ForwardParams
}

export interface ForwardSummary {
  id: number
  alpha_id: number | null
  name: string | null
  formula: string
  universe: string[] 
  params: ForwardParams
  is_running: boolean
  last_execution_date: string | null
  created_at: string
}

export interface ForwardPosition {
  lots: number
  value: number 
}

export interface ForwardHistoryPoint {
  executed_at: string
  portfolio_value: number
  positions: Record<string, ForwardPosition>
}

export function startForward(req: ForwardStartRequest): Promise<ForwardSummary> {
  return apiRequest<ForwardSummary>('/forward', { method: 'POST', json: req })
}

export function stopForward(id: number): Promise<ForwardSummary> {
  return apiRequest<ForwardSummary>(`/forward/${id}/stop`, { method: 'POST' })
}

export function resumeForward(id: number): Promise<ForwardSummary> {
  return apiRequest<ForwardSummary>(`/forward/${id}/resume`, { method: 'POST' })
}

export function listForward(): Promise<ForwardSummary[]> {
  return apiRequest<ForwardSummary[]>('/forward')
}

export function getForward(id: number): Promise<ForwardSummary> {
  return apiRequest<ForwardSummary>(`/forward/${id}`)
}

export function getForwardHistory(id: number): Promise<ForwardHistoryPoint[]> {
  return apiRequest<ForwardHistoryPoint[]>(`/forward/${id}/history`)
}

export function deleteForward(id: number): Promise<void> {
  return apiRequest<void>(`/forward/${id}`, { method: 'DELETE' })
}

export function useForwardTests() {
  return useQuery({ queryKey: ['forward'], queryFn: listForward })
}

export function useForwardTest(id: number | null) {
  return useQuery({
    queryKey: ['forward', id],
    queryFn: () => getForward(id as number),
    enabled: id !== null,
    retry: false,
  })
}

export function useForwardHistory(id: number | null) {
  return useQuery({
    queryKey: ['forward', id, 'history'],
    queryFn: () => getForwardHistory(id as number),
    enabled: id !== null,
  })
}

export function useStartForward() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: startForward,
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ['forward'] }),
  })
}

function useToggleForward(mutationFn: (id: number) => Promise<ForwardSummary>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (updated) => {
      queryClient.setQueryData<ForwardSummary>(['forward', updated.id], updated)
      void queryClient.invalidateQueries({ queryKey: ['forward'] })
    },
  })
}

export function useStopForward() {
  return useToggleForward(stopForward)
}

export function useResumeForward() {
  return useToggleForward(resumeForward)
}

export function useDeleteForward() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteForward,
    onSuccess: (_result, id) => {
      queryClient.removeQueries({ queryKey: ['forward', id] }) // detail + its history
      void queryClient.invalidateQueries({ queryKey: ['forward'] })
    },
  })
}
