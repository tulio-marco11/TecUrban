const rawApiUrl =
  import.meta.env.VITE_API_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  'http://127.0.0.1:8000'

export const API_URL = rawApiUrl.replace(/\/+$/, '')

export const USE_MOCKS = import.meta.env.VITE_USE_MOCK === 'true'

export function initializeMockMode(): void {
  if (import.meta.env.DEV && USE_MOCKS) {
    console.info('LINA: usando dados simulados para demonstração.')
  }
}
