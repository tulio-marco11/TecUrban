export const API_URL =
  import.meta.env.VITE_API_URL?.replace(/\/+$/, '') || 'http://localhost:8000'

export const USE_MOCKS = import.meta.env.VITE_USE_MOCK === 'true'

export function initializeMockMode(): void {
  if (import.meta.env.DEV && USE_MOCKS) {
    console.info('LINA: usando dados simulados para demonstração.')
  }
}
