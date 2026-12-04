import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { DataTable, type DataTableColumn } from '../components/DataTable'
import { RECORD_TYPE_LABELS } from '../hooks/useInputType'
import {
  createIncident,
  createOfficialRecord,
  getCurrentUser,
  getStoredToken,
  listAuditLogs,
  listIncidents,
  listOfficialRecords,
  loginAdmin,
  revokeOfficialRecord,
  setStoredToken,
  updateIncident,
} from '../services/adminService'
import { ApiClientError } from '../services/apiClient'
import type {
  AuditLogItem,
  IncidentItem,
  IncidentSeverity,
  IncidentStatus,
  OfficialRecordItem,
  RecordType,
  ResponsePhase,
  UserProfile,
} from '../types/verification'

const tabs = [
  { id: 'registry', label: 'Registros oficiais' },
  { id: 'incidents', label: 'Incidentes (0–30 min)' },
  { id: 'history', label: 'Auditoria' },
] as const

type AdminTab = (typeof tabs)[number]['id']

const SEVERITY_LABELS: Record<IncidentSeverity, string> = {
  low: 'Baixa',
  medium: 'Média',
  high: 'Alta',
  critical: 'Crítica',
}

const INCIDENT_STATUS_LABELS: Record<IncidentStatus, string> = {
  open: 'Aberto',
  investigating: 'Em investigação',
  contained: 'Contido',
  resolved: 'Resolvido',
  closed: 'Encerrado',
}

const RESPONSE_PHASE_LABELS: Record<ResponsePhase, string> = {
  '0_5_triage': '0–5 min: Triagem',
  '5_10_validation': '5–10 min: Validação',
  '10_15_containment': '10–15 min: Contenção',
  '15_20_communication': '15–20 min: Comunicação',
  '20_30_monitoring': '20–30 min: Monitoramento',
  post_incident: 'Pós-incidente',
}

function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  })
}

export function AdminPage() {
  const [token, setToken] = useState<string | null>(() => getStoredToken())
  const [user, setUser] = useState<UserProfile | null>(null)
  const [authLoading, setAuthLoading] = useState(Boolean(token))
  const [authError, setAuthError] = useState<string | null>(null)

  const [email, setEmail] = useState('admin@lina.com.br')
  const [password, setPassword] = useState('')

  const [activeTab, setActiveTab] = useState<AdminTab>('registry')
  const [records, setRecords] = useState<OfficialRecordItem[]>([])
  const [incidents, setIncidents] = useState<IncidentItem[]>([])
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([])
  const [auditForbidden, setAuditForbidden] = useState(false)
  const [dataLoading, setDataLoading] = useState(false)
  const [feedback, setFeedback] = useState<{ tone: 'ok' | 'err'; text: string } | null>(null)

  // New official record form state
  const [newRecordType, setNewRecordType] = useState<RecordType>('domain')
  const [newRecordValue, setNewRecordValue] = useState('')
  const [newRecordDesc, setNewRecordDesc] = useState('')
  const [submittingRecord, setSubmittingRecord] = useState(false)

  // Revoke inline state
  const [revokingId, setRevokingId] = useState<string | null>(null)
  const [revokeReason, setRevokeReason] = useState('')

  // New incident form state
  const [incTitle, setIncTitle] = useState('')
  const [incDesc, setIncDesc] = useState('')
  const [incSeverity, setIncSeverity] = useState<IncidentSeverity>('high')
  const [incRecordId, setIncRecordId] = useState('')
  const [incRevokeNow, setIncRevokeNow] = useState(false)
  const [submittingIncident, setSubmittingIncident] = useState(false)

  const handleLogout = useCallback(() => {
    setStoredToken(null)
    setToken(null)
    setUser(null)
    setRecords([])
    setIncidents([])
    setAuditLogs([])
    setFeedback(null)
  }, [])

  const loadDashboardData = useCallback(
    async (activeToken: string, activeUser: UserProfile) => {
      setDataLoading(true)
      try {
        const [recResp, incResp] = await Promise.all([
          listOfficialRecords(activeToken),
          listIncidents(activeToken),
        ])
        setRecords(recResp.items)
        setIncidents(incResp.items)

        if (activeUser.role === 'admin' || activeUser.role === 'security') {
          const auditResp = await listAuditLogs(activeToken)
          setAuditLogs(auditResp.items)
          setAuditForbidden(false)
        } else {
          setAuditLogs([])
          setAuditForbidden(true)
        }
      } catch (err) {
        if (err instanceof ApiClientError && err.status === 401) {
          handleLogout()
          setAuthError('Sua sessão expirou. Faça login novamente.')
          return
        }
        setFeedback({
          tone: 'err',
          text: err instanceof Error ? err.message : 'Erro ao carregar dados do painel.',
        })
      } finally {
        setDataLoading(false)
      }
    },
    [handleLogout],
  )

  useEffect(() => {
    if (!token) {
      return
    }
    let cancelled = false
    getCurrentUser(token)
      .then((profile) => {
        if (cancelled) return
        setUser(profile)
        return loadDashboardData(token, profile)
      })
      .catch(() => {
        if (cancelled) return
        handleLogout()
      })
      .finally(() => {
        if (!cancelled) setAuthLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [token, loadDashboardData, handleLogout])

  async function handleLoginSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setAuthError(null)
    setAuthLoading(true)
    try {
      const resp = await loginAdmin(email, password)
      setStoredToken(resp.access_token)
      setToken(resp.access_token)
      setUser(resp.user)
      setPassword('')
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Falha na autenticação.')
    } finally {
      setAuthLoading(false)
    }
  }

  async function handleCreateRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token || !user) return
    setFeedback(null)
    setSubmittingRecord(true)
    try {
      const created = await createOfficialRecord(token, {
        record_type: newRecordType,
        value: newRecordValue,
        description: newRecordDesc,
      })
      setNewRecordValue('')
      setNewRecordDesc('')
      setFeedback({
        tone: 'ok',
        text: `Registro oficial cadastrado e assinado com Ed25519: ${created.normalized_value}`,
      })
      await loadDashboardData(token, user)
    } catch (err) {
      setFeedback({
        tone: 'err',
        text: err instanceof Error ? err.message : 'Não foi possível cadastrar o registro.',
      })
    } finally {
      setSubmittingRecord(false)
    }
  }

  async function handleConfirmRevoke(recordId: string) {
    if (!token || !user) return
    setFeedback(null)
    try {
      await revokeOfficialRecord(token, recordId, revokeReason)
      setRevokingId(null)
      setRevokeReason('')
      setFeedback({
        tone: 'ok',
        text: 'Registro revogado com sucesso e nova versão assinada digitalmente.',
      })
      await loadDashboardData(token, user)
    } catch (err) {
      setFeedback({
        tone: 'err',
        text: err instanceof Error ? err.message : 'Não foi possível revogar o registro.',
      })
    }
  }

  async function handleCreateIncident(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token || !user) return
    setFeedback(null)
    setSubmittingIncident(true)
    try {
      await createIncident(token, {
        title: incTitle,
        description: incDesc,
        severity: incSeverity,
        affected_record_id: incRecordId || null,
        revoke_affected_record: Boolean(incRecordId && incRevokeNow),
        revocation_reason:
          incRecordId && incRevokeNow ? `Contenção de incidente: ${incTitle}` : null,
      })
      setIncTitle('')
      setIncDesc('')
      setIncRecordId('')
      setIncRevokeNow(false)
      setFeedback({
        tone: 'ok',
        text: 'Incidente registrado com sucesso na trilha de resposta.',
      })
      await loadDashboardData(token, user)
    } catch (err) {
      setFeedback({
        tone: 'err',
        text: err instanceof Error ? err.message : 'Não foi possível registrar o incidente.',
      })
    } finally {
      setSubmittingIncident(false)
    }
  }

  async function handleResolveIncident(incidentId: string) {
    if (!token || !user) return
    setFeedback(null)
    try {
      await updateIncident(token, incidentId, {
        status: 'resolved',
        response_phase: 'post_incident',
      })
      setFeedback({ tone: 'ok', text: 'Incidente marcado como resolvido.' })
      await loadDashboardData(token, user)
    } catch (err) {
      setFeedback({
        tone: 'err',
        text: err instanceof Error ? err.message : 'Não foi possível atualizar o incidente.',
      })
    }
  }

  const canWrite = user?.role === 'admin' || user?.role === 'security' || user?.role === 'operator'
  const canRevoke = user?.role === 'admin' || user?.role === 'security'
  const activeRecords = records.filter((item) => item.status === 'active')

  const recordColumns: DataTableColumn<OfficialRecordItem>[] = [
    {
      key: 'record_type',
      header: 'Tipo',
      render: (row) => RECORD_TYPE_LABELS[row.record_type],
    },
    { key: 'normalized_value', header: 'Identificador', mono: true },
    { key: 'description', header: 'Descrição' },
    {
      key: 'status',
      header: 'Status',
      render: (row) => (
        <span
          className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
            row.status === 'active'
              ? 'bg-emerald-50 text-emerald-800'
              : 'bg-rose-50 text-rose-800'
          }`}
        >
          {row.status === 'active' ? `Ativo (v${row.version})` : `Revogado (v${row.version})`}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Ação',
      render: (row) =>
        canRevoke && row.status === 'active' ? (
          revokingId === row.id ? (
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                type="text"
                value={revokeReason}
                onChange={(event) => setRevokeReason(event.target.value)}
                placeholder="Motivo da revogação"
                className="min-h-8 rounded border border-slate-300 px-2 text-xs"
              />
              <button
                type="button"
                onClick={() => void handleConfirmRevoke(row.id)}
                className="rounded bg-rose-600 px-2.5 py-1 text-xs font-bold text-white hover:bg-rose-700"
              >
                Confirmar
              </button>
              <button
                type="button"
                onClick={() => {
                  setRevokingId(null)
                  setRevokeReason('')
                }}
                className="rounded border border-slate-300 px-2 py-1 text-xs text-slate-600"
              >
                Cancelar
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setRevokingId(row.id)}
              className="rounded-md border border-rose-200 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-50"
            >
              Revogar
            </button>
          )
        ) : (
          <span className="text-xs text-slate-400">—</span>
        ),
    },
  ]

  const incidentColumns: DataTableColumn<IncidentItem>[] = [
    { key: 'title', header: 'Incidente' },
    {
      key: 'severity',
      header: 'Gravidade',
      render: (row) => SEVERITY_LABELS[row.severity],
    },
    {
      key: 'response_phase',
      header: 'Fase',
      render: (row) => RESPONSE_PHASE_LABELS[row.response_phase],
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => (
        <span
          className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
            row.status === 'resolved' || row.status === 'closed'
              ? 'bg-emerald-50 text-emerald-800'
              : 'bg-amber-50 text-amber-800'
          }`}
        >
          {INCIDENT_STATUS_LABELS[row.status]}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Ação',
      render: (row) =>
        canWrite && row.status !== 'resolved' && row.status !== 'closed' ? (
          <button
            type="button"
            onClick={() => void handleResolveIncident(row.id)}
            className="rounded-md border border-emerald-200 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-50"
          >
            Marcar resolvido
          </button>
        ) : (
          <span className="text-xs text-slate-400">{formatDateTime(row.created_at)}</span>
        ),
    },
  ]

  const auditColumns: DataTableColumn<AuditLogItem>[] = [
    { key: 'action', header: 'Ação', mono: true },
    { key: 'resource', header: 'Recurso', mono: true },
    {
      key: 'ip_address',
      header: 'Origem',
      mono: true,
      render: (row) => row.ip_address ?? '—',
    },
    {
      key: 'created_at',
      header: 'Data',
      render: (row) => formatDateTime(row.created_at),
    },
  ]

  if (authLoading) {
    return (
      <div className="section-wrap py-16 text-center text-sm text-slate-600">
        Verificando sessão autenticada...
      </div>
    )
  }

  if (!token || !user) {
    return (
      <div className="section-wrap max-w-[460px] py-14 sm:py-20">
        <span className="eyebrow">Acesso restrito</span>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950">
          Painel administrativo
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Autentique-se com uma conta autorizada para gerenciar registros oficiais assinados, incidentes e auditoria.
        </p>

        <form
          onSubmit={handleLoginSubmit}
          className="card-shadow mt-7 space-y-4 rounded-2xl border border-slate-200 bg-white p-6"
        >
          <div>
            <label htmlFor="admin-email" className="block text-xs font-bold text-slate-700">
              E-mail
            </label>
            <input
              id="admin-email"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-1.5 min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm text-slate-900"
            />
          </div>
          <div>
            <label htmlFor="admin-password" className="block text-xs font-bold text-slate-700">
              Senha
            </label>
            <input
              id="admin-password"
              type="password"
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Digite sua senha"
              className="mt-1.5 min-h-11 w-full rounded-lg border border-slate-300 px-3 text-sm text-slate-900"
            />
          </div>
          {authError && (
            <p role="alert" className="rounded-lg bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-800">
              {authError}
            </p>
          )}
          <button
            type="submit"
            className="min-h-11 w-full rounded-lg bg-slate-900 px-4 text-sm font-bold text-white transition hover:bg-slate-800"
          >
            Entrar no painel
          </button>
        </form>
      </div>
    )
  }

  return (
    <div className="section-wrap py-10 sm:py-14">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="eyebrow">Área de operações · API Conectada</span>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950">
            Painel administrativo
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Conectado como <span className="font-semibold text-slate-800">{user.name}</span> ({user.email}) · Perfil:{' '}
            <span className="mono font-semibold text-emerald-700">{user.role}</span>
          </p>
        </div>
        <div className="flex items-center gap-3 self-start sm:self-auto">
          <button
            type="button"
            onClick={() => void loadDashboardData(token, user)}
            className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 text-xs font-bold text-slate-700 hover:bg-slate-50"
          >
            {dataLoading ? 'Atualizando…' : 'Atualizar'}
          </button>
          <button
            type="button"
            onClick={handleLogout}
            className="min-h-10 rounded-lg bg-slate-900 px-3 text-xs font-bold text-white hover:bg-slate-800"
          >
            Sair
          </button>
        </div>
      </div>

      {feedback && (
        <div
          role="status"
          className={`mt-6 rounded-xl border px-4 py-3 text-sm font-medium ${
            feedback.tone === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
              : 'border-rose-200 bg-rose-50 text-rose-900'
          }`}
        >
          {feedback.text}
        </div>
      )}

      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
        <div
          role="tablist"
          aria-label="Seções do painel administrativo"
          className="flex gap-1 overflow-x-auto border-b border-slate-200"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              role="tab"
              id={`tab-${tab.id}`}
              aria-selected={activeTab === tab.id}
              aria-controls="admin-panel-content"
              onClick={() => setActiveTab(tab.id)}
              className={`-mb-px min-h-11 shrink-0 border-b-2 px-3 text-sm font-semibold transition sm:px-4 ${
                activeTab === tab.id
                  ? 'border-emerald-500 text-slate-950'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div id="admin-panel-content" role="tabpanel" aria-labelledby={`tab-${activeTab}`} className="pt-5">
          {activeTab === 'registry' && (
            <>
              {canWrite && (
                <form
                  onSubmit={handleCreateRecord}
                  className="mb-6 grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-4"
                >
                  <div>
                    <label className="block text-xs font-bold text-slate-700">Tipo</label>
                    <select
                      value={newRecordType}
                      onChange={(event) => setNewRecordType(event.target.value as RecordType)}
                      className="mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-xs"
                    >
                      {(Object.keys(RECORD_TYPE_LABELS) as RecordType[]).map((type) => (
                        <option key={type} value={type}>
                          {RECORD_TYPE_LABELS[type]}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700">Valor oficial</label>
                    <input
                      type="text"
                      required
                      value={newRecordValue}
                      onChange={(event) => setNewRecordValue(event.target.value)}
                      placeholder="Ex.: portal.lina.com.br"
                      className="mono mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700">Descrição</label>
                    <input
                      type="text"
                      required
                      minLength={3}
                      value={newRecordDesc}
                      onChange={(event) => setNewRecordDesc(event.target.value)}
                      placeholder="Descrição oficial do item"
                      className="mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  <div className="flex items-end">
                    <button
                      type="submit"
                      disabled={submittingRecord}
                      className="min-h-10 w-full rounded-lg bg-emerald-600 px-4 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-60"
                    >
                      {submittingRecord ? 'Assinando…' : 'Cadastrar e assinar'}
                    </button>
                  </div>
                </form>
              )}

              <DataTable
                columns={recordColumns}
                rows={records}
                rowKey="id"
                emptyMessage="Nenhum registro oficial cadastrado ainda."
              />
            </>
          )}

          {activeTab === 'incidents' && (
            <>
              {canWrite && (
                <form
                  onSubmit={handleCreateIncident}
                  className="mb-6 grid gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-2"
                >
                  <div>
                    <label className="block text-xs font-bold text-slate-700">Título do incidente</label>
                    <input
                      type="text"
                      required
                      minLength={3}
                      value={incTitle}
                      onChange={(event) => setIncTitle(event.target.value)}
                      placeholder="Ex.: Suspeita de phishing no domínio oficial"
                      className="mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700">Gravidade</label>
                    <select
                      value={incSeverity}
                      onChange={(event) => setIncSeverity(event.target.value as IncidentSeverity)}
                      className="mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-xs"
                    >
                      {(Object.keys(SEVERITY_LABELS) as IncidentSeverity[]).map((sev) => (
                        <option key={sev} value={sev}>
                          {SEVERITY_LABELS[sev]}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="sm:col-span-2">
                    <label className="block text-xs font-bold text-slate-700">Descrição e evidências</label>
                    <input
                      type="text"
                      required
                      minLength={5}
                      value={incDesc}
                      onChange={(event) => setIncDesc(event.target.value)}
                      placeholder="Detalhe o relato inicial (protocolo 0–5 min)"
                      className="mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700">
                      Registro oficial afetado (opcional)
                    </label>
                    <select
                      value={incRecordId}
                      onChange={(event) => setIncRecordId(event.target.value)}
                      className="mt-1 min-h-10 w-full rounded-lg border border-slate-300 bg-white px-2 text-xs"
                    >
                      <option value="">Nenhum registro vinculado</option>
                      {activeRecords.map((rec) => (
                        <option key={rec.id} value={rec.id}>
                          [{RECORD_TYPE_LABELS[rec.record_type]}] {rec.normalized_value}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex flex-col justify-end gap-2 sm:flex-row sm:items-center sm:justify-between">
                    {canRevoke && incRecordId ? (
                      <label className="flex items-center gap-2 text-xs font-semibold text-rose-800">
                        <input
                          type="checkbox"
                          checked={incRevokeNow}
                          onChange={(event) => setIncRevokeNow(event.target.checked)}
                        />
                        Revogar registro imediatamente (10–15 min)
                      </label>
                    ) : (
                      <span />
                    )}
                    <button
                      type="submit"
                      disabled={submittingIncident}
                      className="min-h-10 rounded-lg bg-slate-900 px-4 text-xs font-bold text-white hover:bg-slate-800 disabled:opacity-60"
                    >
                      {submittingIncident ? 'Registrando…' : 'Registrar incidente'}
                    </button>
                  </div>
                </form>
              )}

              <DataTable
                columns={incidentColumns}
                rows={incidents}
                rowKey="id"
                emptyMessage="Nenhum incidente registrado."
              />
            </>
          )}

          {activeTab === 'history' && (
            auditForbidden ? (
              <p className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
                A consulta à trilha de auditoria exige perfil <span className="mono font-bold">admin</span> ou{' '}
                <span className="mono font-bold">security</span>.
              </p>
            ) : (
              <DataTable
                columns={auditColumns}
                rows={auditLogs}
                rowKey="id"
                emptyMessage="Nenhum evento de auditoria registrado."
              />
            )
          )}
        </div>
      </section>
    </div>
  )
}
