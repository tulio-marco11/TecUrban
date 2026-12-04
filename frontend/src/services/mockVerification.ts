import type { RecordType, VerifyResponse } from '../types/verification'

export const OFFICIAL_DOMAIN_SAMPLE = 'aurora.finance'
export const OFFICIAL_WALLET_SAMPLE = '0x71C7656EC7ab88b098defB751B7401B5f6d8976F'
export const OFFICIAL_CODE_SAMPLE = 'LINA-2026-0001'
export const UNRECOGNIZED_SAMPLE = 'investimento-seguro.example'

const DEMO_DELAY_MS = 450

function wait(delay: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException('A verificação foi cancelada.', 'AbortError'))
      return
    }

    const cleanup = () => signal?.removeEventListener('abort', handleAbort)
    const timeoutId = window.setTimeout(() => {
      cleanup()
      resolve()
    }, delay)
    const handleAbort = () => {
      window.clearTimeout(timeoutId)
      cleanup()
      reject(new DOMException('A verificação foi cancelada.', 'AbortError'))
    }
    signal?.addEventListener('abort', handleAbort, { once: true })
  })
}

export async function verifyWithMock(
  value: string,
  recordType: RecordType,
  signal?: AbortSignal,
): Promise<VerifyResponse> {
  await wait(DEMO_DELAY_MS, signal)
  if (signal?.aborted) {
    throw new DOMException('A verificação foi cancelada.', 'AbortError')
  }

  const normalized = value.trim().toLowerCase().replace(/\.$/, '')
  const nowIso = new Date().toISOString()

  if (
    (recordType === 'domain' && normalized === OFFICIAL_DOMAIN_SAMPLE) ||
    (recordType === 'wallet' && normalized === OFFICIAL_WALLET_SAMPLE.toLowerCase()) ||
    (recordType === 'message_code' && normalized.toUpperCase() === OFFICIAL_CODE_SAMPLE)
  ) {
    return {
      status: 'official',
      label: 'Oficial',
      reason_code: 'verified_official',
      message: 'Registro oficial válido, ativo e com assinatura digital verificada.',
      disclaimer:
        'Registro confirmado na base oficial da LINA com assinatura digital válida. Sempre confira o contexto completo da comunicação antes de realizar transações.',
      normalized_value: recordType === 'message_code' ? normalized.toUpperCase() : normalized,
      checked_at: nowIso,
      record: {
        id: '00000000-0000-4000-8000-000000000001',
        record_type: recordType,
        value: value.trim(),
        normalized_value: recordType === 'message_code' ? normalized.toUpperCase() : normalized,
        description: 'Aurora Digital Assets — Registro demonstrativo oficial',
        status: 'active',
        version: 1,
        created_at: '2026-11-18T14:30:00Z',
        expires_at: null,
        revoked_at: null,
      },
      signature: {
        verified: true,
        algorithm: 'Ed25519',
        public_key_id: 'lina-ed25519-demo',
        signed_at: '2026-11-18T14:30:00Z',
        payload_hash: 'demo_sha256_hash_000000000000000000000000000000000000000000',
      },
    }
  }

  return {
    status: 'unrecognized',
    label: 'Não reconhecido',
    reason_code: 'not_found',
    message: 'Não foi possível confirmar a autenticidade deste item na base oficial da LINA.',
    disclaimer:
      "Um resultado 'Não reconhecido' não significa automaticamente fraude; pode se tratar de um registro legítimo ainda não cadastrado.",
    normalized_value: value.trim(),
    checked_at: nowIso,
    record: null,
    signature: null,
  }
}
