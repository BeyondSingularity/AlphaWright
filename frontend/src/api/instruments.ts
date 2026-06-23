import { useQuery } from '@tanstack/react-query'
import { apiRequest } from './client'


export interface Universe {
  name: string
  tickers: string[]
}

export function getUniverses(): Promise<Universe[]> {
  return apiRequest<Universe[]>('/instruments/universes')
}

export function useUniverses() {
  return useQuery({
    queryKey: ['universes'],
    queryFn: getUniverses,
    staleTime: Number.POSITIVE_INFINITY,
  })
}
