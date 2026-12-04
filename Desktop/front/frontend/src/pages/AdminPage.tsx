import { useState } from 'react'
import { DataTable, type DataTableColumn } from '../components/DataTable'
import type { ActionHistoryRow, IncidentRow, RegistryRow } from '../types/verification'

const tabs = [
  { id: 'registry', label: 'Gerenciamento de registros' },
  { id: 'incidents', label: 'Incidentes' },
  { id: 'history', label: 'Histórico de ações' },
] as const

type AdminTab = (typeof tabs)[number]['id']

const registryRows: RegistryRow[] = [
  { id: 'REG-0421', name: 'Aurora Digital Assets', identifier: 'aurora.finance', category: 'Plataforma digital', status: 'Verificado' },
  { id: 'REG-0418', name: 'Norte Investimentos', identifier: 'norteinvest.com.br', category: 'Corretora', status: 'Verificado' },
  { id: 'REG-0409', name: 'Atlas Token', identifier: 'ATLS', category: 'Ativo digital', status: 'Em revisão' },
]

const incidentRows: IncidentRow[] = [
  { id: 'INC-0192', subject: 'Variação de domínio reportada', category: 'Domínio semelhante', status: 'Em análise', reportedAt: '02 dez 2026' },
  { id: 'INC-0188', subject: 'Carteira divergente em material público', category: 'Carteira', status: 'Monitoramento', reportedAt: '28 nov 2026' },
]

const historyRows: ActionHistoryRow[] = [
  { id: 'ACT-5831', action: 'Registro revisado', actor: 'Equipe de verificação', target: 'REG-0421', date: '03 dez 2026 · 14:32' },
  { id: 'ACT-5827', action: 'Incidente registrado', actor: 'Equipe de análise', target: 'INC-0192', date: '02 dez 2026 · 10:18' },
  { id: 'ACT-5812', action: 'Dados de domínio atualizados', actor: 'Equipe de verificação', target: 'REG-0418', date: '30 nov 2026 · 16:05' },
]

const registryColumns: DataTableColumn<RegistryRow>[] = [
  { key: 'name', header: 'Registro' },
  { key: 'identifier', header: 'Identificador', mono: true },
  { key: 'category', header: 'Categoria' },
  { key: 'status', header: 'Status', render: (row) => <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${row.status === 'Verificado' ? 'bg-emerald-50 text-emerald-800' : 'bg-amber-50 text-amber-800'}`}>{row.status}</span> },
]

const incidentColumns: DataTableColumn<IncidentRow>[] = [
  { key: 'subject', header: 'Incidente' },
  { key: 'category', header: 'Categoria' },
  { key: 'status', header: 'Status', render: (row) => <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800">{row.status}</span> },
  { key: 'reportedAt', header: 'Data' },
]

const historyColumns: DataTableColumn<ActionHistoryRow>[] = [
  { key: 'action', header: 'Ação' },
  { key: 'actor', header: 'Responsável' },
  { key: 'target', header: 'Referência', mono: true },
  { key: 'date', header: 'Data' },
]

export function AdminPage() {
  const [activeTab, setActiveTab] = useState<AdminTab>('registry')

  return (
    <div className="section-wrap py-10 sm:py-14">
      <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <span className="eyebrow">Área de operações</span>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950">Painel administrativo</h1>
          <p className="mt-2 text-sm text-slate-600">Visão antecipada dos registros e atividades de verificação.</p>
        </div>
        <span role="status" className="inline-flex items-center gap-2 self-start rounded-full border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 sm:self-auto">
          <span className="size-1.5 rounded-full bg-slate-400" />
          Ambiente de Demonstração — Dados Simulados
        </span>
      </div>

      <section className="mt-8 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
        <div role="tablist" aria-label="Seções do painel administrativo" className="flex gap-1 overflow-x-auto border-b border-slate-200">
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
              <div className="mb-4">
                <h2 className="font-bold text-slate-900">Gerenciamento de registros</h2>
                <p className="mt-1 text-sm text-slate-500">Visualização demonstrativa da base de identidades públicas.</p>
              </div>
              <DataTable columns={registryColumns} rows={registryRows} rowKey="id" emptyMessage="Nenhum registro disponível." />
            </>
          )}
          {activeTab === 'incidents' && (
            <>
              <div className="mb-4">
                <h2 className="font-bold text-slate-900">Visualização de incidentes</h2>
                <p className="mt-1 text-sm text-slate-500">Acompanhamento de relatos e sinais em análise.</p>
              </div>
              <DataTable columns={incidentColumns} rows={incidentRows} rowKey="id" emptyMessage="Nenhum incidente disponível." />
            </>
          )}
          {activeTab === 'history' && (
            <>
              <div className="mb-4">
                <h2 className="font-bold text-slate-900">Histórico de ações</h2>
                <p className="mt-1 text-sm text-slate-500">Linha do tempo simulada para demonstração da interface.</p>
              </div>
              <DataTable columns={historyColumns} rows={historyRows} rowKey="id" emptyMessage="Nenhuma ação disponível." />
            </>
          )}
        </div>
      </section>
      <p className="mt-4 text-xs leading-5 text-slate-500">
        Esta visualização não está conectada a serviços de administração. Nenhuma ação modifica dados.
      </p>
    </div>
  )
}
