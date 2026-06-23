
export interface DslErrorPosition {
  line: number
  column: number
}

function messageFromBody(status: number, body: unknown): string {
  if (body !== null && typeof body === 'object' && 'detail' in body) {
    const detail = (body as Record<string, unknown>).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const msgs = detail
        .map((d): string | null =>
          d !== null && typeof d === 'object' && 'msg' in d
            ? String((d as Record<string, unknown>).msg)
            : null,
        )
        .filter((m): m is string => m !== null)
      if (msgs.length > 0) return msgs.join('; ')
    }
  }
  return `Request failed (${status})`
}

function positionFromBody(body: unknown): DslErrorPosition | null {
  if (body !== null && typeof body === 'object') {
    const rec = body as Record<string, unknown>
    if (typeof rec.line === 'number' && typeof rec.column === 'number') {
      return { line: rec.line, column: rec.column }
    }
  }
  return null
}

export class ApiError extends Error {
  readonly status: number
  readonly body: unknown
  readonly position: DslErrorPosition | null

  constructor(status: number, body: unknown) {
    super(messageFromBody(status, body))
    this.name = 'ApiError'
    this.status = status
    this.body = body
    this.position = positionFromBody(body)
  }
}
