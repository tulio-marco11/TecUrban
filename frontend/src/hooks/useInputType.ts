import { useMemo } from 'react'
import { useDebounce } from './useDebounce'
import type { RecordType } from '../types/verification'

export const RECORD_TYPE_LABELS: Record<RecordType, string> = {
  link: 'Link',
  domain: 'Domínio',
  message_code: 'Código de comunicado',
  wallet: 'Carteira',
}

export function detectInputType(value: string): RecordType {
  const query = value.trim()
  if (!query) return 'domain'

  // EVM (0x...), Bitcoin Bech32 (bc1/tb1), or Base58 wallet addresses
  if (
    /^0x[a-f\d]{40}$/i.test(query) ||
    /^(?:bc1|tb1)[a-z\d]{25,87}$/i.test(query) ||
    /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(query)
  ) {
    return 'wallet'
  }

  // Full HTTP(S) URLs
  if (/^https?:\/\//i.test(query)) {
    return 'link'
  }

  // Bare domain names (e.g. aurora.finance, portal.lina.com.br)
  if (/^[a-z\d-]+(?:\.[a-z\d-]+)+\.?$/i.test(query)) {
    return 'domain'
  }

  return 'message_code'
}

export function useInputType(value: string): RecordType {
  const stableValue = useDebounce(value, 120)
  return useMemo(() => detectInputType(stableValue), [stableValue])
}
