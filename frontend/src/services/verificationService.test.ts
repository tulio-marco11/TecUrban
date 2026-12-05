import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiClientError } from './apiClient'
import { verifyRecord } from './verificationService'

describe('verificationService HTTP integration', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('sends canonical { record_type, value } payload and parses VerifyResponse', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          status: 'official',
          label: 'Oficial',
          reason_code: 'verified_official',
          message: 'Registro oficial válido, ativo e com assinatura digital verificada.',
          disclaimer: 'Registro confirmado.',
          normalized_value: 'aurora.finance',
          checked_at: '2026-12-04T00:00:00Z',
          record: null,
          signature: {
            verified: true,
            algorithm: 'Ed25519',
            public_key_id: 'lina-ed25519-v1',
            signed_at: '2026-12-04T00:00:00Z',
            payload_hash: 'abcd1234',
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    const result = await verifyRecord('  aurora.finance  ', 'domain')
    expect(result.status).toBe('official')
    expect(result.signature?.verified).toBe(true)

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(String(url)).toMatch(/\/api\/v1\/verify$/)
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({
      record_type: 'domain',
      value: 'aurora.finance',
    })
  })

  it('parses standardized backend error envelope on 422/429 responses', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({
          error: {
            code: 'VALIDATION_ERROR',
            message: 'Dados de entrada inválidos.',
            details: [{ field: 'body.value', message: 'Domínio inválido.' }],
          },
        }),
        { status: 422, headers: { 'Content-Type': 'application/json' } },
      ),
    )

    try {
      await verifyRecord('invalido', 'domain')
      expect.fail('Expected ApiClientError to be thrown')
    } catch (error) {
      expect(error).toBeInstanceOf(ApiClientError)
      expect((error as ApiClientError).code).toBe('VALIDATION_ERROR')
      expect((error as ApiClientError).message).toMatch(/Domínio inválido/i)
    }
  })

  it('rejects malformed response payload that breaks the contract', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(JSON.stringify({ unexpected: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    await expect(verifyRecord('aurora.finance', 'domain')).rejects.toThrow(
      /formato de verificação inválido/i,
    )
  })
})
