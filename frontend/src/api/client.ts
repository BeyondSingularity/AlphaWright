import { clearToken, getToken } from '../auth/token'
import { ApiError } from './errors'



const BASE = '/api'

interface RequestOptions {
  method?: string
  json?: unknown
  form?: Record<string, string>
  signal?: AbortSignal
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', json, form, signal } = options
  const headers: Record<string, string> = {}

  const token = getToken()
  if (token !== null) headers.Authorization = `Bearer ${token}`

  let body: string | undefined
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form !== undefined) {
    headers['Content-Type'] = 'application/x-www-form-urlencoded'
    body = new URLSearchParams(form).toString()
  }

  const res = await fetch(`${BASE}${path}`, { method, headers, body, signal })

  if (res.status === 401) {
    clearToken()
    window.dispatchEvent(new Event('auth:unauthorized'))
  }

  if (!res.ok) {
    const errorBody: unknown = await res.json().catch(() => null)
    throw new ApiError(res.status, errorBody)
  }

  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}
