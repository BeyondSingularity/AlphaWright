import { useQuery } from '@tanstack/react-query'
import { apiRequest } from './client'
import type { Localized } from './types'


export interface OperatorDoc {
  name: string
  arity: string
  signature: string
  meaning: Localized
  example: string
}

export interface InputDoc {
  name: string
  meaning: Localized
}

export interface SpecialForm {
  form: string
  meaning: Localized
  example: string
}

export interface Vocabulary {
  operators: OperatorDoc[]
  inputs: InputDoc[]
  indclass_levels: string[]
  special_forms: SpecialForm[]
}

export function getVocabulary(): Promise<Vocabulary> {
  return apiRequest<Vocabulary>('/dsl/vocabulary')
}

export function useVocabulary() {
  return useQuery({
    queryKey: ['dsl-vocabulary'],
    queryFn: getVocabulary,
    staleTime: Number.POSITIVE_INFINITY,
  })
}

export interface PreviewResult {
  timestamps: string[]
  tickers: string[]
  inputs: Record<string, (number | null)[][]>
  signal: (number | null)[][]
  sectors: string[] | null
}

export function previewFormula(formula: string): Promise<PreviewResult> {
  return apiRequest<PreviewResult>('/dsl/preview', { method: 'POST', json: { formula } })
}
