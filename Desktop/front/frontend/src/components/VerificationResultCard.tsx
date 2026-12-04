import type { VerificationResult } from '../types/verification'
import { StatusBadge } from './StatusBadge'

interface VerificationResultCardProps {
  result: VerificationResult
  onCheckAgain: () => void
}

export function VerificationResultCard({
  result,
  onCheckAgain,
}: VerificationResultCardProps) {
  if (result.status === 'not_recognized') {
    return (
      <section
        aria-labelledby="result-heading"
        className="rounded-2xl border border-amber-200 bg-white p-5 shadow-sm sm:p-7"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="result-heading" className="text-lg font-bold text-slate-900">Resultado da consulta</h2>
          <StatusBadge status="not_recognized" />
        </div>
        <p className="mono mt-5 break-all rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
          {result.query}
        </p>
        <div role="status" className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-950">
          <p className="font-bold">Atenção: informação não encontrada na base oficial.</p>
          <p className="mt-1">
            A ausência de um registro no LINA não significa necessariamente que ele seja uma fraude.
            A base pode não incluir todos os ativos ou serviços. Confirme os dados por canais
            independentes e tenha cautela adicional antes de tomar qualquer decisão.
          </p>
        </div>
        <button
          type="button"
          onClick={onCheckAgain}
          className="mt-5 text-sm font-bold text-slate-700 underline decoration-slate-300 underline-offset-4 hover:text-slate-950"
        >
          Fazer outra verificação
        </button>
      </section>
    )
  }

  const { record } = result
  const details = [
    { label: 'Domínio oficial', value: record.official_domain, mono: true },
    { label: 'Código do ativo', value: record.asset_code, mono: true },
    { label: 'Rede', value: record.network, mono: false },
    { label: 'Carteira verificada', value: record.wallet_address, mono: true },
  ]

  return (
    <section
      aria-labelledby="result-heading"
      className="rounded-2xl border border-emerald-200 bg-white p-5 shadow-sm sm:p-7"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="result-heading" className="text-lg font-bold text-slate-900">Resultado da consulta</h2>
        <StatusBadge status="official" />
      </div>
      <div className="mt-5 flex items-start gap-4">
        <span className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" className="size-6">
            <path d="m5 12 4.2 4.2L19 6.5" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </span>
        <div>
          <p className="text-xl font-bold text-slate-950">{record.name}</p>
          <p className="mt-1 text-sm text-slate-500">{record.category}</p>
        </div>
      </div>
      <dl className="mt-6 grid gap-px overflow-hidden rounded-xl border border-slate-200 bg-slate-200 sm:grid-cols-2">
        {details.map((detail) => (
          <div key={detail.label} className="min-w-0 bg-slate-50 p-4">
            <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">{detail.label}</dt>
            <dd className={`mt-2 break-all text-sm text-slate-800 ${detail.mono ? 'mono' : 'font-medium'}`}>
              {detail.value}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-xs leading-5 text-slate-500">
        Registro verificado em {new Date(record.verified_at).toLocaleDateString('pt-BR', { timeZone: 'UTC' })}.
        A confirmação indica correspondência na base oficial, não uma recomendação de investimento.
      </p>
      <button
        type="button"
        onClick={onCheckAgain}
        className="mt-4 text-sm font-bold text-slate-700 underline decoration-slate-300 underline-offset-4 hover:text-slate-950"
      >
        Fazer outra verificação
      </button>
    </section>
  )
}
