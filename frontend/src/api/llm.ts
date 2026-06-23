import { apiRequest } from './client'

export interface TranslateResult {
  dsl: string
  type: string
}

export function translateFormula(prompt: string): Promise<TranslateResult> {
  return apiRequest<TranslateResult>('/llm/translate', { method: 'POST', json: { prompt } })
}
