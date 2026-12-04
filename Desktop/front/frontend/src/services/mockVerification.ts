import type {
  QueryType,
  VerificationResult,
} from '../types/verification'

export const OFFICIAL_SAMPLE = 'aurora.finance'
export const UNRECOGNIZED_SAMPLE = 'investimento-seguro.example'

const DEMO_DELAY_MS = 600

const OFFICIAL_RESULT: VerificationResult = {
  status: 'official',
  query: OFFICIAL_SAMPLE,
  query_type: 'domain',
  message: 'Este registro consta na base oficial do LINA.',
  record: {
    name: 'Aurora Digital Assets',
    category: 'Plataforma de ativos digitais',
    official_domain: OFFICIAL_SAMPLE,
    asset_code: 'AURA',
    network: 'Ethereum',
    wallet_address: '0x71C7656EC7ab88b098defB751B7401B5f6d8976F',
    verified_at: '2026-11-18T14:30:00Z',
  },
}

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
  query: string,
  queryType: QueryType,
  signal?: AbortSignal,
): Promise<VerificationResult> {
  await wait(DEMO_DELAY_MS, signal)
  if (signal?.aborted) {
    throw new DOMException('A verificação foi cancelada.', 'AbortError')
  }

  const normalizedQuery = query
    .trim()
    .toLowerCase()
    .replace(/^https?:\/\//, '')
    .replace(/^www\./, '')
    .split('/')[0]
  if (normalizedQuery === OFFICIAL_SAMPLE) {
    return {
      ...OFFICIAL_RESULT,
      query,
      query_type: queryType,
    }
  }

  return {
    status: 'not_recognized',
    query,
    query_type: queryType,
    message:
      'Este identificador não foi encontrado na base oficial do LINA. Isso não significa necessariamente que seja uma fraude.',
  }
}
