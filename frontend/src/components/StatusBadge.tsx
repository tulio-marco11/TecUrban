import type { VerificationReasonCode, VerificationStatus } from '../types/verification'

interface StatusBadgeProps {
  status: VerificationStatus
  reasonCode?: VerificationReasonCode
}

export function StatusBadge({ status, reasonCode }: StatusBadgeProps) {
  if (status === 'official') {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-800 ring-1 ring-inset ring-emerald-200">
        <span className="size-1.5 rounded-full bg-emerald-500" />
        Registro oficial
      </span>
    )
  }

  if (reasonCode === 'revoked' || reasonCode === 'signature_invalid') {
    return (
      <span className="inline-flex items-center gap-2 rounded-full bg-rose-50 px-3 py-1.5 text-xs font-bold text-rose-800 ring-1 ring-inset ring-rose-200">
        <span className="size-1.5 rounded-full bg-rose-500" />
        {reasonCode === 'revoked' ? 'Registro revogado' : 'Assinatura inválida'}
      </span>
    )
  }

  return (
    <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-800 ring-1 ring-inset ring-amber-200">
      <span className="size-1.5 rounded-full bg-amber-500" />
      {reasonCode === 'expired' ? 'Registro expirado' : 'Não reconhecido'}
    </span>
  )
}
