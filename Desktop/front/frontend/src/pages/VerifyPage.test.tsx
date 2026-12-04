import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { VerifyPage } from './VerifyPage'
import { verifyRecord } from '../services/verificationService'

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

  it('detects URL and wallet inputs and allows a manual type override', async () => {
    renderVerifyPage()
    const queryInput = screen.getByLabelText('O que você deseja verificar?')

    fireEvent.change(queryInput, { target: { value: 'https://example.com/path' } })
    expect(await screen.findByText('Link', { selector: 'span.font-bold' })).toBeInTheDocument()

    fireEvent.change(queryInput, {
      target: { value: '0x71C7656EC7ab88b098defB751B7401B5f6d8976F' },
    })
    expect(await screen.findByText('Carteira', { selector: 'span.font-bold' })).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Tipo de identificador'), {
      target: { value: 'asset_code' },
    })
    expect(screen.getByText('Código de ativo', { selector: 'span.font-bold' })).toBeInTheDocument()
  })

  it('shows loading and then the official record', async () => {
    let resolveVerification: ((value: Awaited<ReturnType<typeof verifyRecord>>) => void) | undefined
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
      query: 'aurora.finance',
      query_type: 'domain',
      message: 'Registro oficial.',
      record: {
        name: 'Aurora Digital Assets',
        category: 'Plataforma de ativos digitais',
        official_domain: 'aurora.finance',
        asset_code: 'AURA',
        network: 'Ethereum',
        wallet_address: '0x71C7656EC7ab88b098defB751B7401B5f6d8976F',
        verified_at: '2026-11-18T14:30:00Z',
      },
    })

    expect(await screen.findByText('Aurora Digital Assets')).toBeInTheDocument()
    expect(screen.getByText('Registro oficial')).toBeInTheDocument()
  })

  it('explains that an unrecognized entry is not necessarily fraud', async () => {
    mockedVerifyRecord.mockResolvedValue({
      status: 'not_recognized',
      query: 'investimento-seguro.example',
      query_type: 'domain',
      message: 'Não encontrado.',
    })

    renderVerifyPage()
    fireEvent.click(screen.getByRole('button', { name: /investimento-seguro\.example/i }))
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    expect(await screen.findByText(/não significa necessariamente que ele seja uma fraude/i)).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(/cautela adicional/i)
  })
})
