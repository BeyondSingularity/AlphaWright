import { useQuery } from '@tanstack/react-query'
import { apiRequest } from './client'
import type { Localized } from './types'



export interface Template {
  slug: string
  category: string
  formula: string
  name: Localized
  description: Localized
}

export function getCatalog(): Promise<Template[]> {
  return apiRequest<Template[]>('/catalog')
}

export function useCatalog() {
  return useQuery({
    queryKey: ['catalog'],
    queryFn: getCatalog,
    staleTime: Number.POSITIVE_INFINITY,
  })
}
