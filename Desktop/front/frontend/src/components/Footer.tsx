import { Link } from 'react-router-dom'

export function Footer() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="section-wrap flex flex-col gap-3 py-6 text-sm text-slate-500 sm:flex-row sm:items-center sm:justify-between">
        <p>Clareza antes de investir. LINA © 2026.</p>
        <div className="flex items-center gap-5">
          <Link to="/verify" className="hover:text-slate-900">Verificar um registro</Link>
          <span className="mono text-xs text-slate-400">INFORMAÇÃO, NÃO RECOMENDAÇÃO</span>
        </div>
      </div>
    </footer>
  )
}
