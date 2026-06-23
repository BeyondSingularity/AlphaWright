import { apiRequest } from './client'
import { ApiError } from './errors'

export interface ValidateResult {
  formula: string
  type: string
}

export function validateFormula(formula: string, signal?: AbortSignal): Promise<ValidateResult> {
  return apiRequest<ValidateResult>('/alphas/validate', {
    method: 'POST',
    json: { formula },
    signal,
  })
}

export type ValidationState =
  | { status: 'empty' }
  | { status: 'valid'; type: string }
  | { status: 'invalid'; message: string; line: number | null; column: number | null }

export function validationFromError(error: unknown): ValidationState {
  if (error instanceof ApiError) {
    const pos = error.position
    const hasPos = pos !== null && pos.line >= 1 && pos.column >= 1
    return {
      status: 'invalid',
      message: error.message,
      line: hasPos ? pos.line : null,
      column: hasPos ? pos.column : null,
    }
  }
  return { status: 'invalid', message: String(error), line: null, column: null }
}
