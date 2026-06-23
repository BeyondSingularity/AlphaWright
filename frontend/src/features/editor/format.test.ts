import { describe, expect, it } from 'vitest'
import { formatCell, groupBySector } from './format'

describe('formatCell', () => {
  it('renders null (warm-up / non-finite) as an em dash', () => {
    expect(formatCell(null)).toBe('—')
  })

  it('renders zero plainly', () => {
    expect(formatCell(0)).toBe('0')
  })

  it('trims to ~4 significant figures', () => {
    expect(formatCell(0.123456)).toBe('0.1235')
    expect(formatCell(1234.5678)).toBe('1235')
  })

  it('keeps a negative sign', () => {
    expect(formatCell(-0.5)).toBe('-0.5')
  })
})

describe('groupBySector', () => {
  it('groups tickers by sector in first-appearance order', () => {
    expect(
      groupBySector(
        ['AAA', 'BBB', 'CCC', 'DDD', 'EEE'],
        ['energy', 'energy', 'energy', 'financial', 'financial'],
      ),
    ).toEqual([
      ['energy', ['AAA', 'BBB', 'CCC']],
      ['financial', ['DDD', 'EEE']],
    ])
  })
})
