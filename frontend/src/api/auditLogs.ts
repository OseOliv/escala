import { apiFetch } from './client'

export type AuditAction = 'CREATE' | 'UPDATE' | 'DELETE' | 'PUBLISH' | 'GENERATE'

export interface AuditLog {
  id: string
  company_id: string
  actor_user_id: string | null
  entity_type: string
  entity_id: string
  action: AuditAction
  before_data: Record<string, unknown> | null
  after_data: Record<string, unknown> | null
  created_at: string
}

export interface AuditLogFilters {
  entity_type?: string
  entity_id?: string
  limit?: number
}

export function listAuditLogs(
  token: string,
  filters: AuditLogFilters = {},
): Promise<AuditLog[]> {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== '') {
      search.set(key, String(value))
    }
  }
  const query = search.toString()
  return apiFetch<AuditLog[]>(`/api/v1/audit-logs${query ? `?${query}` : ''}`, { token })
}
