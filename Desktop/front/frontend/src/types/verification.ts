export type QueryType = 'url' | 'domain' | 'asset_code' | 'wallet_address'

export type VerificationStatus = 'official' | 'not_recognized'

export interface VerificationRequest {
  query: string
  query_type: QueryType
}

export interface OfficialRecord {
  name: string
  category: string
  official_domain: string
  asset_code: string
  network: string
  wallet_address: string
  verified_at: string
}

export interface OfficialVerificationResult {
  status: 'official'
  query: string
  query_type: QueryType
  record: OfficialRecord
  message: string
}

export interface UnrecognizedVerificationResult {
  status: 'not_recognized'
  query: string
  query_type: QueryType
  message: string
}

export type VerificationResult =
  | OfficialVerificationResult
  | UnrecognizedVerificationResult

export interface ApiErrorResponse {
  detail?: string
  message?: string
}

export interface IncidentRow {
  id: string
  subject: string
  category: string
  status: string
  reportedAt: string
}

export interface ActionHistoryRow {
  id: string
  action: string
  actor: string
  target: string
  date: string
}

export interface RegistryRow {
  id: string
  name: string
  identifier: string
  category: string
  status: string
}
