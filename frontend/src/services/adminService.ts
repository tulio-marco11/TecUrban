import { apiRequest } from './apiClient'
import type {
  AuditLogListResponse,
  CreateIncidentRequest,
  CreateOfficialRecordRequest,
  IncidentItem,
  IncidentListResponse,
  OfficialRecordItem,
  OfficialRecordListResponse,
  TokenResponse,
  UpdateIncidentRequest,
  UserProfile,
} from '../types/verification'

const TOKEN_STORAGE_KEY = 'lina_access_token'

export function getStoredToken(): string | null {
  try {
    return window.sessionStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      window.sessionStorage.setItem(TOKEN_STORAGE_KEY, token)
    } else {
      window.sessionStorage.removeItem(TOKEN_STORAGE_KEY)
    }
  } catch {
    // Ignore storage unavailability in restricted browser modes
  }
}

export async function loginAdmin(
  email: string,
  password: string,
): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: { email: email.trim(), password },
  })
}

export async function getCurrentUser(token: string): Promise<UserProfile> {
  return apiRequest<UserProfile>('/api/v1/auth/me', { token })
}

export async function listOfficialRecords(
  token: string,
): Promise<OfficialRecordListResponse> {
  return apiRequest<OfficialRecordListResponse>('/api/v1/records?limit=100', { token })
}

export async function createOfficialRecord(
  token: string,
  payload: CreateOfficialRecordRequest,
): Promise<OfficialRecordItem> {
  return apiRequest<OfficialRecordItem>('/api/v1/records', {
    method: 'POST',
    body: payload,
    token,
  })
}

export async function revokeOfficialRecord(
  token: string,
  recordId: string,
  reason: string,
): Promise<OfficialRecordItem> {
  return apiRequest<OfficialRecordItem>(`/api/v1/records/${recordId}/revoke`, {
    method: 'POST',
    body: { reason },
    token,
  })
}

export async function listIncidents(token: string): Promise<IncidentListResponse> {
  return apiRequest<IncidentListResponse>('/api/v1/incidents?limit=100', { token })
}

export async function createIncident(
  token: string,
  payload: CreateIncidentRequest,
): Promise<IncidentItem> {
  return apiRequest<IncidentItem>('/api/v1/incidents', {
    method: 'POST',
    body: payload,
    token,
  })
}

export async function updateIncident(
  token: string,
  incidentId: string,
  payload: UpdateIncidentRequest,
): Promise<IncidentItem> {
  return apiRequest<IncidentItem>(`/api/v1/incidents/${incidentId}`, {
    method: 'PATCH',
    body: payload,
    token,
  })
}

export async function listAuditLogs(token: string): Promise<AuditLogListResponse> {
  return apiRequest<AuditLogListResponse>('/api/v1/audit-logs?limit=100', { token })
}
