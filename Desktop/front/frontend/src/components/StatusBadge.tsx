import type { VerificationStatus } from '../types/verification'

interface StatusBadgeProps {
  status: VerificationStatus
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const isOfficial = status === 'official'
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-bold ${
        isOfficial
          ? 'bg-emerald-50 text-emerald-800 ring-1 ring-inset ring-emerald-200'
          : 'bg-amber-50 text-amber-800 ring-1 ring-inset ring-amber-200'
      }`}
    >
      <span className={`size-1.5 rounded-full ${isOfficial ? 'bg-emerald-500' : 'bg-amber-500'}`} />
      {isOfficial ? 'Registro oficial' : 'Não reconhecido'}
    </span>
  )
}
