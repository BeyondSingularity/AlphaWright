import { describe, expect, it } from 'vitest'
import { formatDateTime } from './datetime'

describe('formatDateTime', () => {
  it('formats as HH:MM DD/MM/YYYY in local time, zero-padded', () => {
    const local = new Date(2026, 0, 5, 9, 7) 
    expect(formatDateTime(local.toISOString())).toBe('09:07 05/01/2026')
  })
})
