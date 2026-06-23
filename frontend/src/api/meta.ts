import { useQuery } from '@tanstack/react-query'
import { apiRequest } from './client'
import type { Meta } from './types'

export function getMeta(): Promise<Meta> {
  return apiRequest<Meta>('/meta')
}

export function useMeta() {
  return useQuery({ queryKey: ['meta'], queryFn: getMeta, staleTime: Number.POSITIVE_INFINITY })
}
