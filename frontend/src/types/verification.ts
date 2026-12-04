export type RecordType = 'link' | 'domain' | 'message_code' | 'wallet'

export type RecordStatus = 'active' | 'revoked'

export type VerificationStatus = 'official' | 'unrecognized'

export type VerificationReasonCode =
  | 'verified_official'
  | 'not_found'
  | 'revoked'
  | 'expired'
  | 'signature_invalid'

export interface VerifyRequest {
  record_type: RecordType
  value: string
}

export interface VerifyRecordSummary {
  id: string
  record_type: RecordType
  value: string
  normalized_value: string
  description: string
  status: RecordStatus
  version: number
  created_at: string
  expires_at: string | null
  revoked_at: string | null
}

export interface VerifySignatureSummary {
  verified: boolean
  algorithm: string | null
  public_key_id: string | null
  signed_at: string | null
  payload_hash: string | null
}

export interface VerifyResponse {
  status: VerificationStatus
  label: string
  reason_code: VerificationReasonCode
  message: string
  disclaimer: string
  normalized_value: string
  checked_at: string
  record: VerifyRecordSummary | null
  signature: VerifySignatureSummary | null
}

export interface PublicKeyResponse {
  public_key_id: string
  algorithm: string
  public_key_pem: string
}

export type UserRole = 'admin' | 'security' | 'operator' | 'viewer'

export interface UserProfile {
  id: string
  name: string
  email: string
  role: UserRole
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  user: UserProfile
}

export interface SignatureMetadata {
  id: string
  record_version: number
  algorithm: string
  signature: string
  public_key_id: string
  payload_hash: string
  signed_at: string
}

export interface OfficialRecordItem {
  id: string
  record_type: RecordType
  value: string
  normalized_value: string
  description: string
  status: RecordStatus
  version: number
  created_by: string | null
  created_at: string
  updated_at: string
  expires_at: string | null
  revoked_at: string | null
  revocation_reason: string | null
  latest_signature: SignatureMetadata | null
}

export interface OfficialRecordListResponse {
  items: OfficialRecordItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateOfficialRecordRequest {
  record_type: RecordType
  value: string
  description: string
  expires_at?: string | null
}

export type IncidentSeverity = 'low' | 'medium' | 'high' | 'critical'

export type IncidentStatus =
  | 'open'
  | 'investigating'
  | 'contained'
  | 'resolved'
  | 'closed'

export type ResponsePhase =
  | '0_5_triage'
  | '5_10_validation'
  | '10_15_containment'
  | '15_20_communication'
  | '20_30_monitoring'
  | 'post_incident'

export interface IncidentItem {
  id: string
  title: string
  description: string
  severity: IncidentSeverity
  status: IncidentStatus
  response_phase: ResponsePhase
  affected_record_id: string | null
  created_by: string | null
  created_at: string
  updated_at: string
  resolved_at: string | null
}

export interface IncidentListResponse {
  items: IncidentItem[]
  total: number
  limit: number
  offset: number
}

export interface CreateIncidentRequest {
  title: string
  description: string
  severity: IncidentSeverity
  response_phase?: ResponsePhase
  affected_record_id?: string | null
  revoke_affected_record?: boolean
  revocation_reason?: string | null
}

export interface UpdateIncidentRequest {
  title?: string
  description?: string
  severity?: IncidentSeverity
  status?: IncidentStatus
  response_phase?: ResponsePhase
}

export interface AuditLogItem {
  id: string
  user_id: string | null
  action: string
  resource: string
  details: Record<string, unknown> | null
  ip_address: string | null
  created_at: string
}

export interface AuditLogListResponse {
  items: AuditLogItem[]
  total: number
  limit: number
  offset: number
}

export interface ApiErrorDetail {
  field?: string | null
  message: string
  type?: string | null
}

export interface ApiErrorEnvelope {
  error?: {
    code?: string
    message?: string
    details?: ApiErrorDetail[]
  }
  detail?: string
  message?: string
}
