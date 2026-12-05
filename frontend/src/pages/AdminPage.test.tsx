import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as adminService from '../services/adminService'
import { AdminPage } from './AdminPage'

vi.mock('../services/adminService', () => ({
  getStoredToken: vi.fn(),
  setStoredToken: vi.fn(),
  loginAdmin: vi.fn(),
  getCurrentUser: vi.fn(),
  listOfficialRecords: vi.fn(),
  createOfficialRecord: vi.fn(),
  revokeOfficialRecord: vi.fn(),
  listIncidents: vi.fn(),
  createIncident: vi.fn(),
  updateIncident: vi.fn(),
  listAuditLogs: vi.fn(),
}))

function renderAdminPage() {
  return render(
    <MemoryRouter>
      <AdminPage />
    </MemoryRouter>,
  )
}

describe('AdminPage', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(adminService.getStoredToken).mockReturnValue(null)
  })

  it('renders login form when unauthenticated and shows error on failed login', async () => {
    vi.mocked(adminService.loginAdmin).mockRejectedValue(
      new Error('E-mail ou senha inválidos.'),
    )

    renderAdminPage()
    expect(screen.getByLabelText('E-mail')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('Senha'), {
      target: { value: 'SenhaErrada123!' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Entrar no painel' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(/inválidos/i)
  })

  it('loads records, incidents, and audit logs for authenticated admin', async () => {
    vi.mocked(adminService.getStoredToken).mockReturnValue('fake-jwt-token')
    vi.mocked(adminService.getCurrentUser).mockResolvedValue({
      id: 'u1',
      name: 'Administrador LINA',
      email: 'admin@lina.com.br',
      role: 'admin',
      is_active: true,
      created_at: '2026-12-04T00:00:00Z',
      updated_at: '2026-12-04T00:00:00Z',
    })
    vi.mocked(adminService.listOfficialRecords).mockResolvedValue({
      items: [
        {
          id: 'r1',
          record_type: 'domain',
          value: 'aurora.finance',
          normalized_value: 'aurora.finance',
          description: 'Domínio oficial Aurora',
          status: 'active',
          version: 1,
          created_by: 'u1',
          created_at: '2026-12-04T00:00:00Z',
          updated_at: '2026-12-04T00:00:00Z',
          expires_at: null,
          revoked_at: null,
          revocation_reason: null,
          latest_signature: null,
        },
      ],
      total: 1,
      limit: 100,
      offset: 0,
    })
    vi.mocked(adminService.listIncidents).mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    })
    vi.mocked(adminService.listAuditLogs).mockResolvedValue({
      items: [
        {
          id: 'a1',
          user_id: 'u1',
          action: 'RECORD_CREATED',
          resource: 'official_records:r1',
          details: null,
          ip_address: '127.0.0.1',
          created_at: '2026-12-04T00:00:00Z',
        },
      ],
      total: 1,
      limit: 100,
      offset: 0,
    })

    renderAdminPage()

    expect(await screen.findByText('aurora.finance')).toBeInTheDocument()
    expect(screen.getByText(/Administrador LINA/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('tab', { name: 'Auditoria' }))
    expect(await screen.findByText('RECORD_CREATED')).toBeInTheDocument()
  })

  it('enforces RBAC notice on Audit tab for operator users', async () => {
    vi.mocked(adminService.getStoredToken).mockReturnValue('op-jwt')
    vi.mocked(adminService.getCurrentUser).mockResolvedValue({
      id: 'u2',
      name: 'Operador',
      email: 'op@lina.com.br',
      role: 'operator',
      is_active: true,
      created_at: '2026-12-04T00:00:00Z',
      updated_at: '2026-12-04T00:00:00Z',
    })
    vi.mocked(adminService.listOfficialRecords).mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    })
    vi.mocked(adminService.listIncidents).mockResolvedValue({
      items: [],
      total: 0,
      limit: 100,
      offset: 0,
    })

    renderAdminPage()
    await waitFor(() => expect(screen.getByRole('tab', { name: 'Auditoria' })).toBeInTheDocument())

    fireEvent.click(screen.getByRole('tab', { name: 'Auditoria' }))
    expect(
      await screen.findByText(/A consulta à trilha de auditoria exige perfil/i),
    ).toBeInTheDocument()
  })
})
