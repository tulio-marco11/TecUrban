import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { verifyRecord } from '../services/verificationService'
import { VerifyPage } from './VerifyPage'

vi.mock('../services/verificationService', () => ({
  verifyRecord: vi.fn(),
}))

const mockedVerifyRecord = vi.mocked(verifyRecord)

function renderVerifyPage() {
  return render(
    <MemoryRouter>
      <VerifyPage />
    </MemoryRouter>,
  )
}

describe('LINA Verify', () => {
  beforeEach(() => {
    mockedVerifyRecord.mockReset()
  })

  it('renders the query input and example shortcuts', () => {
    renderVerifyPage()

    expect(screen.getByLabelText('O que você deseja verificar?')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /aurora\.finance/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /investimento-seguro\.example/i })).toBeInTheDocument()
  })

  it('detects link and wallet inputs and allows a manual type override', async () => {
    renderVerifyPage()
    const queryInput = screen.getByLabelText('O que você deseja verificar?')

    fireEvent.change(queryInput, { target: { value: 'https://aurora.finance/comunicados' } })
    expect(await screen.findByText('Link', { selector: 'span.font-bold' })).toBeInTheDocument()

    fireEvent.change(queryInput, {
      target: { value: '0x71C7656EC7ab88b098defB751B7401B5f6d8976F' },
    })
    expect(await screen.findByText('Carteira', { selector: 'span.font-bold' })).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Tipo de identificador'), {
      target: { value: 'message_code' },
    })
    expect(
      screen.getByText('Código de comunicado', { selector: 'span.font-bold' }),
    ).toBeInTheDocument()
  })

  it('shows loading and then renders the signed official record', async () => {
    let resolveVerification:
      | ((value: Awaited<ReturnType<typeof verifyRecord>>) => void)
      | undefined
    mockedVerifyRecord.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveVerification = resolve
        }),
    )

    renderVerifyPage()
    fireEvent.change(screen.getByLabelText('O que você deseja verificar?'), {
      target: { value: 'aurora.finance' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    expect(screen.getByRole('status')).toHaveTextContent(/consultando os registros oficiais/i)
    resolveVerification?.({
      status: 'official',
      label: 'Oficial',
      reason_code: 'verified_official',
      message: 'Registro oficial válido, ativo e com assinatura digital verificada.',
      disclaimer:
        'Registro confirmado na base oficial da LINA com assinatura digital válida.',
      normalized_value: 'aurora.finance',
      checked_at: '2026-12-04T00:00:00Z',
      record: {
        id: '00000000-0000-4000-8000-000000000001',
        record_type: 'domain',
        value: 'aurora.finance',
        normalized_value: 'aurora.finance',
        description: 'Aurora Digital Assets — Domínio oficial',
        status: 'active',
        version: 1,
        created_at: '2026-11-18T14:30:00Z',
        expires_at: null,
        revoked_at: null,
      },
      signature: {
        verified: true,
        algorithm: 'Ed25519',
        public_key_id: 'lina-ed25519-v1',
        signed_at: '2026-11-18T14:30:00Z',
        payload_hash: 'abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890',
      },
    })

    expect(
      await screen.findByText('Aurora Digital Assets — Domínio oficial'),
    ).toBeInTheDocument()
    expect(screen.getByText('Registro oficial')).toBeInTheDocument()
    expect(screen.getByText(/Ed25519 verificada/i)).toBeInTheDocument()
  })

  it('explains that an unrecognized entry is not automatically fraud', async () => {
    mockedVerifyRecord.mockResolvedValue({
      status: 'unrecognized',
      label: 'Não reconhecido',
      reason_code: 'not_found',
      message: 'Não foi possível confirmar a autenticidade deste item na base oficial da LINA.',
      disclaimer:
        "Um resultado 'Não reconhecido' não significa automaticamente fraude; pode se tratar de um registro legítimo ainda não cadastrado.",
      normalized_value: 'investimento-seguro.example',
      checked_at: '2026-12-04T00:00:00Z',
      record: null,
      signature: null,
    })

    renderVerifyPage()
    fireEvent.click(screen.getByRole('button', { name: /investimento-seguro\.example/i }))
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    expect(
      await screen.findByText(/não significa automaticamente fraude/i),
    ).toBeInTheDocument()
    expect(screen.getByText('Não reconhecido')).toBeInTheDocument()
  })

  it('clearly flags a revoked record', async () => {
    mockedVerifyRecord.mockResolvedValue({
      status: 'unrecognized',
      label: 'Não reconhecido',
      reason_code: 'revoked',
      message: 'Atenção: este registro constava na base oficial, mas foi revogado e não é mais válido.',
      disclaimer:
        "Um resultado 'Não reconhecido' não significa automaticamente fraude; pode se tratar de um registro legítimo ainda não cadastrado.",
      normalized_value: 'antigo.lina.com.br',
      checked_at: '2026-12-04T00:00:00Z',
      record: {
        id: '00000000-0000-4000-8000-000000000002',
        record_type: 'domain',
        value: 'antigo.lina.com.br',
        normalized_value: 'antigo.lina.com.br',
        description: 'Domínio descontinuado',
        status: 'revoked',
        version: 2,
        created_at: '2026-11-10T10:00:00Z',
        expires_at: null,
        revoked_at: '2026-12-01T12:00:00Z',
      },
      signature: {
        verified: false,
        algorithm: 'Ed25519',
        public_key_id: 'lina-ed25519-v1',
        signed_at: '2026-12-01T12:00:00Z',
        payload_hash: '123456',
      },
    })

    renderVerifyPage()
    fireEvent.change(screen.getByLabelText('O que você deseja verificar?'), {
      target: { value: 'antigo.lina.com.br' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    expect(await screen.findByText('Registro revogado')).toBeInTheDocument()
    expect(screen.getByText(/foi revogado e não é mais válido/i)).toBeInTheDocument()
  })
})
