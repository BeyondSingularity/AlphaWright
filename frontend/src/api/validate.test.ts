import { describe, expect, it } from 'vitest'
import { ApiError } from './errors'
import { validationFromError } from './validate'

describe('validationFromError', () => {
  it('keeps a real source position', () => {
    const err = new ApiError(422, { detail: "unknown input 'foobar'", line: 1, column: 6 })
    expect(validationFromError(err)).toEqual({
      status: 'invalid',
      message: "unknown input 'foobar'",
      line: 1,
      column: 6,
    })
  })

  it('treats the -1/-1 sentinel (unparseable formula) as no position', () => {
    const err = new ApiError(422, { detail: 'could not parse formula', line: -1, column: -1 })
    expect(validationFromError(err)).toMatchObject({ status: 'invalid', line: null, column: null })
  })

  it('handles a non-ApiError (e.g. a network failure)', () => {
    expect(validationFromError(new Error('network down'))).toMatchObject({
      status: 'invalid',
      line: null,
      column: null,
    })
  })
})
