import { apiRequest } from './apiClient'
import { USE_MOCKS } from './config'
import { verifyWithMock } from './mockVerification'
import type {
  PublicKeyResponse,
  RecordType,
  VerifyRequest,
  VerifyResponse,
} from '../types/verification'

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isVerifyResponse(value: unknown): value is VerifyResponse {
  if (!isObject(value)) return false
  return (
    (value.status === 'official' || value.status === 'unrecognized') &&
    typeof value.label === 'string' &&
    typeof value.reason_code === 'string' &&
    typeof value.message === 'string' &&
    typeof value.disclaimer === 'string' &&
    typeof value.normalized_value === 'string' &&
    typeof value.checked_at === 'string'
  )
}

export async function verifyRecord(
  value: string,
  recordType: RecordType,
  signal?: AbortSignal,
): Promise<VerifyResponse> {
  if (USE_MOCKS) {
    return verifyWithMock(value, recordType, signal)
  }

  const request: VerifyRequest = {
    record_type: recordType,
    value: value.trim(),
  }

  const payload = await apiRequest<unknown>('/api/v1/verify', {
    method: 'POST',
    body: request,
    signal,
  })

  if (!isVerifyResponse(payload)) {
    throw new Error('A API retornou um formato de verificação inválido.')
  }

  return payload
}

export async function getPublicKey(signal?: AbortSignal): Promise<PublicKeyResponse> {
  return apiRequest<PublicKeyResponse>('/api/v1/public-key', { signal })
}
