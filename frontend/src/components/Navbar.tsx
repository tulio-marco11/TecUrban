import { NavLink } from 'react-router-dom'

const links = [
  { to: '/', label: 'Início', end: true },
  { to: '/verify', label: 'LINA Verify', end: false },
  { to: '/admin', label: 'Painel', end: false },
]

export function Navbar() {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/95 backdrop-blur">
      <div className="section-wrap flex min-h-[72px] items-center justify-between gap-5">
        <NavLink to="/" aria-label="LINA — página inicial" className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-xl bg-slate-900 text-emerald-300">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className="size-6">
              <path d="M12 2.8 20 6v5.5c0 5-3.4 8.2-8 9.7-4.6-1.5-8-4.7-8-9.7V6l8-3.2Z" stroke="currentColor" strokeWidth="1.7" />
              <path d="m8.6 12.1 2.2 2.2 4.7-4.8" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
          <span className="hidden text-xl font-extrabold tracking-[0.16em] text-slate-900 min-[360px]:inline">LINA</span>
        </NavLink>

        <nav aria-label="Navegação principal" className="flex items-center gap-0 sm:gap-2">
          {links.map(({ to, label, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `rounded-lg px-2 py-2 text-xs font-semibold transition-colors sm:px-4 sm:text-sm ${
                  isActive
                    ? 'bg-slate-100 text-slate-950'
                    : 'text-slate-500 hover:bg-slate-50 hover:text-slate-900'
                }`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  )
}
