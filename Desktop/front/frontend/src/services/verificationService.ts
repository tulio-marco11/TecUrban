import { API_URL, USE_MOCKS } from './config'
import { verifyWithMock } from './mockVerification'
import type {
  QueryType,
  VerificationRequest,
  VerificationResult,
} from '../types/verification'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isQueryType(value: unknown): value is QueryType {
  return (
    value === 'url' ||
    value === 'domain' ||
    value === 'asset_code' ||
    value === 'wallet_address'
  )
}

function isOfficialRecord(value: unknown): boolean {
  if (!isRecord(value)) return false
  return [
    'name',
    'category',
    'official_domain',
    'asset_code',
    'network',
    'wallet_address',
    'verified_at',
  ].every((key) => typeof value[key] === 'string')
}

function isVerificationResult(value: unknown): value is VerificationResult {
  if (!isRecord(value)) return false
  return (
    (value.status === 'official' || value.status === 'not_recognized') &&
    typeof value.query === 'string' &&
    isQueryType(value.query_type) &&
    typeof value.message === 'string' &&
    (value.status !== 'official' || isOfficialRecord(value.record))
  )
}

async function readError(response: Response): Promise<string> {
  let payload: unknown
  try {
    payload = await response.json()
  } catch {
    return `Não foi possível concluir a verificação (HTTP ${response.status}).`
  }

  if (!isRecord(payload)) {
    return `Não foi possível concluir a verificação (HTTP ${response.status}).`
  }

  return (
    (typeof payload.detail === 'string' && payload.detail) ||
    (typeof payload.message === 'string' && payload.message) ||
    `Não foi possível concluir a verificação (HTTP ${response.status}).`
  )
}

export async function verifyRecord(
  query: string,
  queryType: QueryType,
  signal?: AbortSignal,
): Promise<VerificationResult> {
  if (USE_MOCKS) {
    return verifyWithMock(query, queryType, signal)
  }

  const request: VerificationRequest = {
    query: query.trim(),
    query_type: queryType,
  }

  const response = await fetch(`${API_URL}/api/v1/verify`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(request),
    signal,
  })

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  const payload: unknown = await response.json()
  if (!isVerificationResult(payload)) {
    throw new Error('A API retornou um formato de verificação inválido.')
  }

  return payload
}
