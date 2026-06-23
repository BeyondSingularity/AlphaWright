export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split('-')
  return `${day}/${month}/${year}`
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${pad(d.getHours())}:${pad(d.getMinutes())} ${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()}`
}

const isoLocal = (d: Date): string => {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export const todayIso = (): string => isoLocal(new Date())

export const yesterdayIso = (): string => {
  const d = new Date()
  d.setDate(d.getDate() - 1)
  return isoLocal(d)
}

export const yearBeforeYesterdayIso = (): string => {
  const d = new Date()
  d.setDate(d.getDate() - 1)
  d.setFullYear(d.getFullYear() - 1)
  return isoLocal(d)
}
