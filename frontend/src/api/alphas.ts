import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'


export interface Alpha {
  id: number
  name: string
  formula: string
  description: string | null
  ai_summary: Record<string, string>
  created_at: string
  updated_at: string
}

export interface AlphaCreate {
  name: string
  formula: string
  description: string | null
}

export type AlphaUpdate = Partial<AlphaCreate>

export function listAlphas(): Promise<Alpha[]> {
  return apiRequest<Alpha[]>('/alphas')
}

export function getAlpha(id: number): Promise<Alpha> {
  return apiRequest<Alpha>(`/alphas/${id}`)
}

export function createAlpha(payload: AlphaCreate): Promise<Alpha> {
  return apiRequest<Alpha>('/alphas', { method: 'POST', json: payload })
}

export function updateAlpha(id: number, payload: AlphaUpdate): Promise<Alpha> {
  return apiRequest<Alpha>(`/alphas/${id}`, { method: 'PATCH', json: payload })
}

export function deleteAlpha(id: number): Promise<void> {
  return apiRequest<void>(`/alphas/${id}`, { method: 'DELETE' })
}


export interface SummaryResult {
  lang: string
  summary: string
}

export function summarizeAlpha(id: number, lang: string): Promise<SummaryResult> {
  return apiRequest<SummaryResult>(`/alphas/${id}/summary?lang=${lang}`, { method: 'POST' })
}

export function useAlphas() {
  return useQuery({ queryKey: ['alphas'], queryFn: listAlphas })
}

export function useAlpha(id: number | null) {
  return useQuery({
    queryKey: ['alpha', id],
    queryFn: () => getAlpha(id as number),
    enabled: id !== null,
    retry: false, 
  })
}

export function useCreateAlpha() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createAlpha,
    onSuccess: (created) => {
      queryClient.setQueryData(['alpha', created.id], created)
      void queryClient.invalidateQueries({ queryKey: ['alphas'] })
    },
  })
}

export function useUpdateAlpha() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: AlphaUpdate }) => updateAlpha(id, payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(['alpha', updated.id], updated)
      void queryClient.invalidateQueries({ queryKey: ['alphas'] })
    },
  })
}

export function useDeleteAlpha() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteAlpha,
    onSuccess: (_result, id) => {
      queryClient.removeQueries({ queryKey: ['alpha', id] })
      void queryClient.invalidateQueries({ queryKey: ['alphas'] })
    },
  })
}

export function useSummarizeAlpha() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, lang }: { id: number; lang: string }) => summarizeAlpha(id, lang),
    onSuccess: (result, { id }) => {
      
      queryClient.setQueryData<Alpha>(['alpha', id], (old) =>
        old ? { ...old, ai_summary: { ...old.ai_summary, [result.lang]: result.summary } } : old,
      )
    },
  })
}
