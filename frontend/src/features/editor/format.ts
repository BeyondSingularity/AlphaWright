export function formatCell(value: number | null): string {
  if (value === null) return '—'
  if (value === 0) return '0'
  return Number.parseFloat(value.toPrecision(4)).toString()
}

export function groupBySector(tickers: string[], sectors: string[]): [string, string[]][] {
  const groups = new Map<string, string[]>()
  for (let i = 0; i < tickers.length; i++) {
    const sector = sectors[i] ?? ''
    const names = groups.get(sector) ?? []
    names.push(tickers[i])
    groups.set(sector, names)
  }
  return [...groups.entries()]
}
