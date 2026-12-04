import { useMemo } from 'react'
import { useDebounce } from './useDebounce'
import type { QueryType } from '../types/verification'

export const QUERY_TYPE_LABELS: Record<QueryType, string> = {
  url: 'Link',
  domain: 'Domínio',
  asset_code: 'Código de ativo',
  wallet_address: 'Carteira',
}

export function detectInputType(value: string): QueryType {
  const query = value.trim()
  if (!query) return 'domain'

  if (/^(0x[a-f\d]{40}|[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[a-z\d]{25,90})$/i.test(query)) {
    return 'wallet_address'
  }
  if (/^(https?:\/\/|www\.)/i.test(query) || /\/.+/.test(query)) {
    return 'url'
  }
  if (
    /^[a-z\d-]+(?:\.[a-z\d-]+)+(?::\d+)?$/i.test(query) ||
    /^[a-z\d-]+(?:\.[a-z\d-]+)+(?::\d+)?\/?$/i.test(query)
  ) {
    return 'domain'
  }
  return 'asset_code'
}

export function useInputType(value: string): QueryType {
  const stableValue = useDebounce(value, 120)
  return useMemo(() => detectInputType(stableValue), [stableValue])
}
