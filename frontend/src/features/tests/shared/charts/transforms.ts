import type { BacktestHistory } from '../../../../api/backtests'
import type { ReplayHistory } from '../../../../api/replays'

export interface EquityCostHistory {
  timestamps: string[]
  equity: (number | null)[]
  costs: (number | null)[]
}

export interface Point {
  t: string
  value: number | null
}

const finite = (x: number | null): x is number => x !== null && Number.isFinite(x)

export function equityReturnSeries(history: EquityCostHistory): Point[] {
  const base = history.equity.find(finite) ?? null
  return history.timestamps.map((t, i) => {
    const e = history.equity[i]
    const value = base !== null && base !== 0 && finite(e) ? e / base - 1 : null
    return { t, value }
  })
}

export function drawdownSeries(history: EquityCostHistory): Point[] {
  let peak = Number.NEGATIVE_INFINITY
  return history.timestamps.map((t, i) => {
    const e = history.equity[i]
    if (!finite(e)) return { t, value: null }
    if (e > peak) peak = e
    return { t, value: peak > 0 ? e / peak - 1 : null }
  })
}

export function costSeries(history: EquityCostHistory): Point[] {
  return history.timestamps.map((t, i) => {
    const c = history.costs[i]
    return { t, value: finite(c) ? c : null }
  })
}

export interface HeatmapData {
  tickers: string[]
  timestamps: string[]
  color: (number | null)[][]
  raw: (number | null)[][]
}

const clamp1 = (x: number): number => Math.max(-1, Math.min(1, x))

function order(
  tickers: string[],
  timestamps: string[],
  raw: (number | null)[][],
  color: (number | null)[][],
): HeatmapData {
  const rows = tickers.map((ticker, i) => {
    let sumAbs = 0
    let maxAbs = 0
    for (const v of raw[i]) {
      if (v !== null) {
        const a = Math.abs(v)
        sumAbs += a
        if (a > maxAbs) maxAbs = a
      }
    }
    return { ticker, raw: raw[i], color: color[i], sumAbs, maxAbs }
  })
  const kept = rows.filter((r) => r.maxAbs > 0).sort((a, b) => b.sumAbs - a.sumAbs)
  return {
    tickers: kept.map((r) => r.ticker),
    timestamps,
    raw: kept.map((r) => r.raw),
    color: kept.map((r) => r.color),
  }
}

export function backtestHoldingsMatrix(history: BacktestHistory, cap: number | null): HeatmapData {
  const norm = cap !== null && cap > 0 ? cap : 1
  const raw: (number | null)[][] = []
  const color: (number | null)[][] = []
  for (let j = 0; j < history.tickers.length; j++) {
    const rawRow: (number | null)[] = []
    const colorRow: (number | null)[] = []
    for (let i = 0; i < history.timestamps.length; i++) {
      const w = history.weights[i][j]
      if (finite(w)) {
        rawRow.push(w)
        colorRow.push(clamp1(w / norm))
      } else {
        rawRow.push(null)
        colorRow.push(null)
      }
    }
    raw.push(rawRow)
    color.push(colorRow)
  }
  return order(history.tickers, history.timestamps, raw, color)
}

export function replayHoldingsMatrix(history: ReplayHistory, cap: number | null): HeatmapData {
  const norm = cap !== null && cap > 0 ? cap : 1
  const gross = history.values.map((row) =>
    row.reduce((acc: number, v) => acc + (finite(v) ? Math.abs(v) : 0), 0),
  )
  const raw: (number | null)[][] = []
  const color: (number | null)[][] = []
  for (let j = 0; j < history.tickers.length; j++) {
    const rawRow: (number | null)[] = []
    const colorRow: (number | null)[] = []
    for (let i = 0; i < history.timestamps.length; i++) {
      const v = history.values[i][j]
      if (finite(v)) {
        rawRow.push(v)
        colorRow.push(gross[i] > 0 ? clamp1(v / gross[i] / norm) : null)
      } else {
        rawRow.push(null)
        colorRow.push(null)
      }
    }
    raw.push(rawRow)
    color.push(colorRow)
  }
  return order(history.tickers, history.timestamps, raw, color)
}
