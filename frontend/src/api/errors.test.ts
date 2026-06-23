import { describe, expect, it } from 'vitest'
import { ApiError } from './errors'

describe('ApiError', () => {
  it('uses the FastAPI detail string as the message', () => {
    const err = new ApiError(400, { detail: 'The broker rejected this token.' })
    expect(err.status).toBe(400)
    expect(err.message).toBe('The broker rejected this token.')
  })

  it('joins FastAPI validation error messages', () => {
    const err = new ApiError(422, {
      detail: [{ loc: ['body', 'email'], msg: 'value is not a valid email address' }],
    })
    expect(err.message).toContain('valid email')
  })

  it('falls back to a generic message when there is no detail', () => {
    const err = new ApiError(500, null)
    expect(err.message).toContain('500')
  })

  it('extracts a DSL source position when present', () => {
    const err = new ApiError(422, { detail: 'unexpected token', line: 1, column: 7 })
    expect(err.position).toEqual({ line: 1, column: 7 })
  })
})
