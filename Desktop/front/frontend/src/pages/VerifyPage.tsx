import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { QUERY_TYPE_LABELS, useInputType } from '../hooks/useInputType'
import { useVerification } from '../hooks/useVerification'
import { OFFICIAL_SAMPLE, UNRECOGNIZED_SAMPLE } from '../services/mockVerification'
import type { QueryType } from '../types/verification'
import { VerificationResultCard } from '../components/VerificationResultCard'

const queryTypes = Object.keys(QUERY_TYPE_LABELS) as QueryType[]

export function VerifyPage() {
  const [searchParams] = useSearchParams()
  const initialQuery = searchParams.get('query') ?? ''
  const [query, setQuery] = useState(initialQuery)
  const detectedType = useInputType(query)
  const [selectedType, setSelectedType] = useState<QueryType | undefined>(() =>
    initialQuery ? detectedType : 'domain',
  )
  const { state, verify, retry, reset } = useVerification()

  function updateQuery(value: string) {
    setQuery(value)
    setSelectedType(undefined)
    reset()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void verify(query, currentType)
  }

  function chooseExample(value: string) {
    setQuery(value)
    setSelectedType('domain')
    reset()
  }

  function startOver() {
    setQuery('')
    setSelectedType('domain')
    reset()
  }

  const currentType = selectedType ?? detectedType

  return (
    <div className="section-wrap max-w-[900px] py-12 sm:py-16">
      <div className="text-center">
        <span className="eyebrow">LINA Verify</span>
        <h1 className="mt-4 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">Verifique antes de confiar.</h1>
        <p className="mx-auto mt-4 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base">
          Consulte domínios, links, códigos de ativos e endereços de carteira na base oficial.
        </p>
      </div>

      <section className="card-shadow mt-9 rounded-2xl border border-slate-200 bg-white p-5 sm:p-8">
        <form onSubmit={submit}>
          <label htmlFor="verification-query" className="text-sm font-bold text-slate-800">
            O que você deseja verificar?
          </label>
          <div className="mt-2 flex flex-col gap-3 sm:flex-row">
            <input
              id="verification-query"
              name="query"
              type="text"
              autoComplete="url"
              value={query}
              onChange={(event) => updateQuery(event.target.value)}
              placeholder="Ex.: aurora.finance ou endereço de carteira"
              className="mono min-h-12 min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-4 text-sm text-slate-900 placeholder:font-sans placeholder:text-slate-400"
              aria-describedby="input-detection"
            />
            <button
              type="submit"
              disabled={state.status === 'loading'}
              className="inline-flex min-h-12 items-center justify-center gap-2 rounded-lg bg-slate-900 px-6 text-sm font-bold text-white transition hover:bg-slate-800 disabled:cursor-wait disabled:opacity-70"
            >
              {state.status === 'loading' ? (
                <>
                  <span className="size-4 animate-spin rounded-full border-2 border-white/40 border-t-white" aria-hidden="true" />
                  Verificando
                </>
              ) : 'Verificar'}
            </button>
          </div>
          <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p id="input-detection" className="text-xs text-slate-500">
              Tipo identificado: <span className="font-bold text-slate-700">{QUERY_TYPE_LABELS[currentType]}</span>
            </p>
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">
              Alterar tipo
              <select
                aria-label="Tipo de identificador"
                value={currentType}
                onChange={(event) => setSelectedType(event.target.value as QueryType)}
                className="min-h-9 rounded-md border border-slate-300 bg-white px-2 text-xs text-slate-800"
              >
                {queryTypes.map((type) => <option key={type} value={type}>{QUERY_TYPE_LABELS[type]}</option>)}
              </select>
            </label>
          </div>
          {state.status === 'error' && !state.retryable && (
            <p role="alert" className="mt-3 text-sm font-medium text-amber-800">{state.message}</p>
          )}
        </form>

        <div className="mt-6 border-t border-slate-100 pt-5">
          <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Exemplos para testar</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => chooseExample(OFFICIAL_SAMPLE)}
              className="mono rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700 hover:border-emerald-300 hover:bg-emerald-50"
            >
              aurora.finance <span className="font-sans text-emerald-700">· oficial</span>
            </button>
            <button
              type="button"
              onClick={() => chooseExample(UNRECOGNIZED_SAMPLE)}
              className="mono rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700 hover:border-amber-300 hover:bg-amber-50"
            >
              investimento-seguro.example <span className="font-sans text-amber-700">· não reconhecido</span>
            </button>
          </div>
        </div>
      </section>

      <div className="mt-6" aria-live="polite">
        {state.status === 'loading' && (
          <div role="status" className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-700">
            <span className="size-5 animate-spin rounded-full border-2 border-slate-200 border-t-emerald-600" aria-hidden="true" />
            Consultando os registros oficiais do LINA...
          </div>
        )}
        {state.status === 'error' && state.retryable && (
          <div role="alert" className="flex flex-col gap-4 rounded-xl border border-amber-200 bg-amber-50 p-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-bold text-amber-950">Não foi possível concluir a consulta.</p>
              <p className="mt-1 text-sm text-amber-900">{state.message}</p>
            </div>
            <button type="button" onClick={retry} className="min-h-10 shrink-0 rounded-lg border border-amber-300 px-4 text-sm font-bold text-amber-950 hover:bg-amber-100">
              Tentar novamente
            </button>
          </div>
        )}
        {state.status === 'success' && (
          <VerificationResultCard result={state.result} onCheckAgain={startOver} />
        )}
      </div>

      <p className="mt-7 text-center text-xs leading-5 text-slate-500">
        Uma consulta não substitui sua própria análise. Não compartilhe chaves privadas ou frases de recuperação.
      </p>
    </div>
  )
}
