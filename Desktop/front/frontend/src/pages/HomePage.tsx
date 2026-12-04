import { Link } from 'react-router-dom'

const pillars = [
  {
    number: '01',
    title: 'Identidade verificável',
    description: 'Compare domínios, códigos e carteiras com registros oficiais em uma consulta simples.',
  },
  {
    number: '02',
    title: 'Sinais com contexto',
    description: 'Resultados claros distinguem o que foi confirmado do que apenas não foi localizado.',
  },
  {
    number: '03',
    title: 'Decisão mais consciente',
    description: 'Informação acessível para investigar antes de confiar seus recursos a um serviço.',
  },
]

export function HomePage() {
  return (
    <>
      <section className="overflow-hidden bg-slate-950 text-white">
        <div className="section-wrap relative grid min-h-[560px] items-center gap-12 py-16 lg:grid-cols-[1.08fr_0.92fr] lg:py-24">
          <div className="pointer-events-none absolute -right-32 -top-56 size-[540px] rounded-full border border-white/[0.06]" />
          <div className="pointer-events-none absolute -right-16 -top-40 size-[410px] rounded-full border border-white/[0.06]" />
          <div className="relative z-10">
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-300/20 bg-emerald-300/10 px-3 py-1.5 text-xs font-semibold tracking-wide text-emerald-200">
              <span className="size-1.5 rounded-full bg-emerald-300" />
              CONFIANÇA COMEÇA COM VERIFICAÇÃO
            </span>
            <h1 className="mt-7 max-w-[650px] text-4xl font-semibold leading-[1.08] tracking-tight sm:text-5xl lg:text-[60px]">
              Invista com mais clareza. <span className="text-emerald-300">Verifique antes.</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-7 text-slate-300 sm:text-lg">
              O LINA ajuda você a conferir domínios, ativos digitais e carteiras antes de confiar.
              Uma camada de informação para decisões mais conscientes.
            </p>
            <div className="mt-9 flex flex-wrap items-center gap-4">
              <Link to="/verify" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-emerald-400 px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-emerald-300">
                Verificar agora
                <span aria-hidden="true">→</span>
              </Link>
              <a href="#como-funciona" className="px-2 py-3 text-sm font-semibold text-slate-300 hover:text-white">
                Conheça a proposta
              </a>
            </div>
            <div className="mt-10 flex items-center gap-3 border-t border-white/10 pt-5 text-xs text-slate-400">
              <span className="flex size-7 items-center justify-center rounded-full border border-white/15 text-emerald-300" aria-hidden="true">✓</span>
              Informação independente. Você continua no controle da decisão.
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[470px]">
            <div className="absolute -inset-8 rounded-[34px] bg-emerald-400/[0.07] blur-2xl" />
            <div className="relative rounded-2xl border border-white/10 bg-slate-900/90 p-5 shadow-2xl sm:p-7">
              <div className="flex items-center justify-between border-b border-white/10 pb-5">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-400">LINA Verify</p>
                  <p className="mt-1 text-sm font-semibold text-white">Verificação de identidade</p>
                </div>
                <span className="flex size-10 items-center justify-center rounded-xl bg-emerald-400/10 text-emerald-300" aria-hidden="true">
                  <svg viewBox="0 0 24 24" fill="none" className="size-5">
                    <path d="M12 2.8 20 6v5.5c0 5-3.4 8.2-8 9.7-4.6-1.5-8-4.7-8-9.7V6l8-3.2Z" stroke="currentColor" strokeWidth="1.6" />
                    <path d="m8.6 12.1 2.2 2.2 4.7-4.8" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
                  </svg>
                </span>
              </div>
              <div className="mt-5 rounded-lg border border-white/10 bg-slate-950 px-4 py-3">
                <p className="text-[10px] uppercase tracking-[0.14em] text-slate-500">Identificador consultado</p>
                <p className="mono mt-2 text-sm text-slate-200">aurora.finance</p>
              </div>
              <div className="mt-4 rounded-lg border border-emerald-300/20 bg-emerald-300/[0.07] p-4">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-sm font-bold text-white">Aurora Digital Assets</span>
                  <span className="rounded-full bg-emerald-300/15 px-2.5 py-1 text-[10px] font-bold text-emerald-200">OFICIAL</span>
                </div>
                <p className="mt-2 text-xs text-slate-400">Domínio e ativo encontrados na base oficial.</p>
                <div className="mono mt-4 flex items-center justify-between border-t border-white/10 pt-3 text-[10px] text-slate-400">
                  <span>ATIVO</span><span className="text-slate-200">AURA</span>
                </div>
              </div>
              <p className="mt-5 text-center text-[10px] tracking-wide text-slate-500">DADOS DEMONSTRATIVOS</p>
            </div>
            <div className="absolute -bottom-5 -left-5 hidden rounded-xl border border-slate-700 bg-slate-800 px-4 py-3 shadow-xl sm:block">
              <p className="text-[10px] uppercase tracking-wide text-slate-400">Consulta segura</p>
              <p className="mt-1 text-xs font-semibold text-emerald-300">Contexto, não promessa.</p>
            </div>
          </div>
        </div>
      </section>

      <section id="como-funciona" className="section-wrap py-20 sm:py-24">
        <div className="max-w-2xl">
          <span className="eyebrow">Segurança com contexto</span>
          <h2 className="mt-4 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">
            Mais informação para confiar com critério.
          </h2>
          <p className="mt-4 text-base leading-7 text-slate-600">
            A LINA organiza sinais de identidade em um lugar acessível. Não promete eliminar riscos:
            oferece um ponto de partida para sua própria diligência.
          </p>
        </div>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {pillars.map((pillar) => (
            <article key={pillar.number} className="rounded-xl border border-slate-200 bg-white p-6 transition hover:-translate-y-0.5 hover:border-slate-300">
              <span className="mono text-xs font-bold text-emerald-700">{pillar.number} / LINA</span>
              <h3 className="mt-6 text-lg font-bold text-slate-900">{pillar.title}</h3>
              <p className="mt-3 text-sm leading-6 text-slate-600">{pillar.description}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="border-y border-slate-200 bg-white">
        <div className="section-wrap flex flex-col gap-6 py-12 md:flex-row md:items-center md:justify-between">
          <div>
            <span className="eyebrow">Comece em segundos</span>
            <h2 className="mt-3 text-2xl font-semibold text-slate-950">Tem um domínio, código ou carteira?</h2>
            <p className="mt-2 text-sm text-slate-600">Consulte a base oficial do LINA antes de seguir.</p>
          </div>
          <Link to="/verify" className="inline-flex min-h-11 items-center justify-center gap-2 self-start rounded-lg bg-slate-900 px-5 py-3 text-sm font-bold text-white hover:bg-slate-800 md:self-auto">
            Abrir LINA Verify <span aria-hidden="true">→</span>
          </Link>
        </div>
      </section>
    </>
  )
}
