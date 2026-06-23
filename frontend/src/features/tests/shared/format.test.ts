import { describe, expect, it } from 'vitest'
import { formatPercent, formatRatio } from './format'

describe('formatPercent', () => {
  it('renders a fraction as a 2-dp percentage', () => {
    expect(formatPercent(0.1234)).toBe('12.34%')
    expect(formatPercent(-0.05)).toBe('-5.00%')
    expect(formatPercent(0)).toBe('0.00%')
  })
  it('renders null / non-finite as an em dash', () => {
    expect(formatPercent(null)).toBe('—')
    expect(formatPercent(Number.NaN)).toBe('—')
  })
})

describe('formatRatio', () => {
  it('renders a ratio to two decimals', () => {
    expect(formatRatio(1.234)).toBe('1.23')
    expect(formatRatio(-0.5)).toBe('-0.50')
  })
  it('renders null / non-finite as an em dash', () => {
    expect(formatRatio(null)).toBe('—')
    expect(formatRatio(Number.POSITIVE_INFINITY)).toBe('—')
  })
})
