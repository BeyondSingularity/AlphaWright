import { describe, expect, it } from 'vitest'
import type { BacktestHistory } from '../../../../api/backtests'
import type { ReplayHistory } from '../../../../api/replays'
import {
  backtestHoldingsMatrix,
  costSeries,
  drawdownSeries,
  type EquityCostHistory,
  equityReturnSeries,
  replayHoldingsMatrix,
} from './transforms'

const history: EquityCostHistory = {
  timestamps: ['d1', 'd2', 'd3'],
  equity: [100, 110, 99],
  costs: [0, 0.001, 0.002],
}

const values = (s: { value: number | null }[]) => s.map((p) => p.value)

describe('chart transforms', () => {
  it('equityReturnSeries is relative to the first finite value', () => {
    const v = values(equityReturnSeries(history))
    expect(v[0]).toBe(0)
    expect(v[1]).toBeCloseTo(0.1)
    expect(v[2]).toBeCloseTo(-0.01)
  })

  it('drawdownSeries measures the fall from the running peak', () => {
    const v = values(drawdownSeries(history))
    expect(v[0]).toBe(0)
    expect(v[1]).toBe(0)
    expect(v[2]).toBeCloseTo(99 / 110 - 1)
  })

  it('costSeries passes the per-day cost through', () => {
    expect(values(costSeries(history))).toEqual([0, 0.001, 0.002])
  })
})

describe('backtestHoldingsMatrix', () => {
  const bt: BacktestHistory = {
    timestamps: ['d1', 'd2'],
    tickers: ['A', 'B', 'C'],
    equity: [100, 100],
    costs: [0, 0],
    weights: [
      [0.1, -0.05, null],
      [0.05, -0.1, 0],
    ],
    trades: [
      [0, 0, 0],
      [0, 0, 0],
    ],
  }

  it('normalizes each weight by the cap and clamps to [-1, 1]', () => {
    const m = backtestHoldingsMatrix(bt, 0.1)
    const a = m.tickers.indexOf('A')
    expect(m.color[a]).toEqual([1, 0.5]) 
    expect(m.raw[a]).toEqual([0.1, 0.05])
    const b = m.tickers.indexOf('B')
    expect(m.color[b]).toEqual([-0.5, -1]) 
  })

  it('drops never-held names and keeps a null weight as a gap', () => {
    const m = backtestHoldingsMatrix(bt, 0.1)
    expect(m.tickers).not.toContain('C') 
    expect(m.tickers).toHaveLength(2)
    const a = m.tickers.indexOf('A')
    expect(m.raw[a]).toEqual([0.1, 0.05])
  })

  it('treats a null cap as uncapped (1)', () => {
    const m = backtestHoldingsMatrix(bt, null)
    const a = m.tickers.indexOf('A')
    expect(m.color[a]).toEqual([0.1, 0.05])
  })
})

describe('replayHoldingsMatrix', () => {
  const rp: ReplayHistory = {
    timestamps: ['d1', 'd2'],
    tickers: ['A', 'B', 'C'],
    equity: [1000, 1000],
    cash: [0, 0],
    costs: [0, 0],
    lots: [
      [1, -1, 0],
      [1, -1, 0],
    ],
    
    values: [
      [600, -400, 0],
      [100, 0, 0],
    ],
  }

  it('normalizes each value by the day gross, then the cap, clamped', () => {
    const m = replayHoldingsMatrix(rp, 0.5)
    const a = m.tickers.indexOf('A')
    expect(m.color[a]).toEqual([1, 1])
    expect(m.raw[a]).toEqual([600, 100]) 
    const b = m.tickers.indexOf('B')
    expect(m.color[b][0]).toBeCloseTo(-0.8)
  })

  it('blanks an all-cash day (gross 0) and drops never-held names', () => {
    const flat: ReplayHistory = {
      ...rp,
      values: [
        [0, 0, 0],
        [50, -50, 0],
      ],
    }
    const m = replayHoldingsMatrix(flat, 0.5)
    expect(m.tickers).not.toContain('C')
    const a = m.tickers.indexOf('A')
    expect(m.color[a][0]).toBeNull()
  })
})
