import { useCallback, useState } from 'react'
import { verifyRecord } from '../services/verificationService'
import type {
  QueryType,
  VerificationResult,
} from '../types/verification'

export type VerificationState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; result: VerificationResult }
  | { status: 'error'; message: string; retryable: boolean }

export function useVerification() {
  const [state, setState] = useState<VerificationState>({ status: 'idle' })
  const [lastQuery, setLastQuery] = useState('')
  const [lastQueryType, setLastQueryType] = useState<QueryType>('domain')

  const verify = useCallback(async (query: string, queryType: QueryType) => {
    const normalizedQuery = query.trim()
    if (!normalizedQuery) {
      setState({
        status: 'error',
        message: 'Digite um identificador para verificar.',
        retryable: false,
      })
      return
    }

    setLastQuery(normalizedQuery)
    setLastQueryType(queryType)
    setState({ status: 'loading' })

    try {
      const result = await verifyRecord(normalizedQuery, queryType)
      setState({ status: 'success', result })
    } catch (error) {
      setState({
        status: 'error',
        message:
          error instanceof Error
            ? error.message
            : 'Não foi possível conectar ao serviço de verificação.',
        retryable: true,
      })
    }
  }, [])

  const retry = useCallback(() => {
    void verify(lastQuery, lastQueryType)
  }, [lastQuery, lastQueryType, verify])

  const reset = useCallback(() => setState({ status: 'idle' }), [])

  return { state, verify, retry, reset }
}
