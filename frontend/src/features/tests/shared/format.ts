const DASH = '—'

export function formatPercent(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return DASH
  return `${(value * 100).toFixed(2)}%`
}

export function formatRatio(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return DASH
  return value.toFixed(2)
}

export function formatRubles(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return DASH
  const rounded = Math.round(value)
  const sign = rounded < 0 ? '-' : ''
  const digits = Math.abs(rounded)
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
  return `${sign}${digits} ₽`
}

export function formatUniverse(universe: string | string[]): string {
  if (Array.isArray(universe)) return universe.join(', ')
  const m = universe.match(/^top(\d+)_(\w+)$/)
  return m ? `Top ${m[1]} ${m[2].toUpperCase()}` : universe
}
