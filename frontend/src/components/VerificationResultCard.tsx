import { RECORD_TYPE_LABELS } from '../hooks/useInputType'
import type { VerifyResponse } from '../types/verification'
import { StatusBadge } from './StatusBadge'

interface VerificationResultCardProps {
  result: VerifyResponse
  onCheckAgain: () => void
}

function formatDatePtBr(isoDate: string): string {
  return new Date(isoDate).toLocaleString('pt-BR', {
    dateStyle: 'short',
    timeStyle: 'short',
  })
}

export function VerificationResultCard({
  result,
  onCheckAgain,
}: VerificationResultCardProps) {
  if (result.status === 'unrecognized') {
    const isCriticalWarning =
      result.reason_code === 'revoked' || result.reason_code === 'signature_invalid'

    const borderClass = isCriticalWarning ? 'border-rose-200' : 'border-amber-200'
    const boxClass = isCriticalWarning
      ? 'border-rose-200 bg-rose-50 text-rose-950'
      : 'border-amber-200 bg-amber-50 text-amber-950'

    const headingText =
      result.reason_code === 'revoked'
        ? 'Atenção: registro oficial revogado.'
        : result.reason_code === 'expired'
          ? 'Atenção: registro oficial expirado.'
          : result.reason_code === 'signature_invalid'
            ? 'Atenção: não foi possível validar a assinatura digital.'
            : 'Atenção: informação não encontrada na base oficial.'

    return (
      <section
        aria-labelledby="result-heading"
        className={`rounded-2xl border ${borderClass} bg-white p-5 shadow-sm sm:p-7`}
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="result-heading" className="text-lg font-bold text-slate-900">
            Resultado da consulta
          </h2>
          <StatusBadge status="unrecognized" reasonCode={result.reason_code} />
        </div>

        <p className="mono mt-5 break-all rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
          {result.normalized_value}
        </p>

        <div role="status" className={`mt-5 rounded-xl border p-4 text-sm leading-6 ${boxClass}`}>
          <p className="font-bold">{headingText}</p>
          <p className="mt-1">{result.message}</p>
          <p className="mt-2 text-xs opacity-90">{result.disclaimer}</p>
        </div>

        {result.record && (
          <dl className="mt-5 grid gap-px overflow-hidden rounded-xl border border-slate-200 bg-slate-200 sm:grid-cols-2">
            <div className="min-w-0 bg-slate-50 p-4">
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Descrição do registro
              </dt>
              <dd className="mt-2 text-sm font-medium text-slate-800">
                {result.record.description}
              </dd>
            </div>
            <div className="min-w-0 bg-slate-50 p-4">
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {result.record.revoked_at ? 'Revogado em' : 'Status / Versão'}
              </dt>
              <dd className="mt-2 text-sm font-medium text-slate-800">
                {result.record.revoked_at
                  ? formatDatePtBr(result.record.revoked_at)
                  : `${result.record.status} (v${result.record.version})`}
              </dd>
            </div>
          </dl>
        )}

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

  const record = result.record
  const signature = result.signature

  const details = [
    {
      label: 'Identificador normalizado',
      value: result.normalized_value,
      mono: true,
    },
    {
      label: 'Tipo de registro',
      value: record ? RECORD_TYPE_LABELS[record.record_type] : 'Oficial',
      mono: false,
    },
    {
      label: 'Assinatura digital',
      value: signature?.verified
        ? `${signature.algorithm ?? 'Ed25519'} verificada (${signature.public_key_id ?? 'chave oficial'})`
        : 'Verificada',
      mono: true,
    },
    {
      label: 'Hash do payload (SHA-256)',
      value: signature?.payload_hash
        ? `${signature.payload_hash.slice(0, 24)}…`
        : '—',
      mono: true,
    },
  ]

  return (
    <section
      aria-labelledby="result-heading"
      className="rounded-2xl border border-emerald-200 bg-white p-5 shadow-sm sm:p-7"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 id="result-heading" className="text-lg font-bold text-slate-900">
          Resultado da consulta
        </h2>
        <StatusBadge status="official" reasonCode={result.reason_code} />
      </div>

      <div className="mt-5 flex items-start gap-4">
        <span
          className="flex size-12 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700"
          aria-hidden="true"
        >
          <svg viewBox="0 0 24 24" fill="none" className="size-6">
            <path
              d="m5 12 4.2 4.2L19 6.5"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </span>
        <div>
          <p className="text-xl font-bold text-slate-950">
            {record?.description ?? result.label}
          </p>
          <p className="mt-1 text-sm text-slate-500">{result.message}</p>
        </div>
      </div>

      <dl className="mt-6 grid gap-px overflow-hidden rounded-xl border border-slate-200 bg-slate-200 sm:grid-cols-2">
        {details.map((detail) => (
          <div key={detail.label} className="min-w-0 bg-slate-50 p-4">
            <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {detail.label}
            </dt>
            <dd
              className={`mt-2 break-all text-sm text-slate-800 ${
                detail.mono ? 'mono' : 'font-medium'
              }`}
            >
              {detail.value}
            </dd>
          </div>
        ))}
      </dl>

      <p className="mt-4 text-xs leading-5 text-slate-500">
        {record
          ? `Versão v${record.version} · Cadastrado em ${formatDatePtBr(record.created_at)}${
              record.expires_at ? ` · Expira em ${formatDatePtBr(record.expires_at)}` : ''
            }. `
          : ''}
        {result.disclaimer}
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
