import { API_URL } from './config'
import type { ApiErrorEnvelope } from '../types/verification'

export class ApiClientError extends Error {
  status: number
  code?: string

  constructor(message: string, status: number, code?: string) {
    super(message)
    this.name = 'ApiClientError'
    this.status = status
    this.code = code
  }
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export async function parseApiError(response: Response): Promise<ApiClientError> {
  let payload: ApiErrorEnvelope | undefined
  try {
    const raw: unknown = await response.json()
    if (isObject(raw)) {
      payload = raw as ApiErrorEnvelope
    }
  } catch {
    return new ApiClientError(
      `Não foi possível concluir a requisição (HTTP ${response.status}).`,
      response.status,
    )
  }

  const envelopeError = payload?.error
  if (envelopeError?.message) {
    const firstDetail = envelopeError.details?.[0]?.message
    const combined =
      firstDetail && firstDetail !== envelopeError.message
        ? `${envelopeError.message} (${firstDetail})`
        : envelopeError.message
    return new ApiClientError(combined, response.status, envelopeError.code)
  }

  const fallback =
    (typeof payload?.detail === 'string' && payload.detail) ||
    (typeof payload?.message === 'string' && payload.message) ||
    `Não foi possível concluir a requisição (HTTP ${response.status}).`

  return new ApiClientError(fallback, response.status)
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
    body?: unknown
    token?: string | null
    signal?: AbortSignal
  } = {},
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
  }

  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }
  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`
  }

  const response = await fetch(`${API_URL}${path}`, {
    method: options.method ?? 'GET',
    headers,
    body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    signal: options.signal,
  })

  if (!response.ok) {
    throw await parseApiError(response)
  }

  return (await response.json()) as T
}
