import type { ForwardHistoryPoint } from '../../api/forward'
import { equityReturnSeries, type Point } from '../tests/shared/charts/transforms'

export function forwardEquitySeries(history: ForwardHistoryPoint[]): Point[] {
  return equityReturnSeries({
    timestamps: history.map((h) => h.executed_at),
    equity: history.map((h) => h.portfolio_value),
    costs: [],
  })
}
