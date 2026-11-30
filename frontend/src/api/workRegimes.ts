import { apiFetch } from './client'

export interface WorkRegime {
  id: string
  company_id: string
  name: string
  work_days: number
  off_days: number
  max_daily_hours: string
  max_weekly_hours: string
  min_intershift_hours: number
  min_intrajornada_minutes_over_6h: number
  min_intrajornada_minutes_4h_to_6h: number
  min_dsr_hours: number
  legal_source_url: string | null
  notes: string | null
  is_active: boolean
}

export interface WorkRegimePayload {
  name: string
  work_days: number
  off_days: number
  max_daily_hours: string
  max_weekly_hours: string
  min_intershift_hours: number
  min_intrajornada_minutes_over_6h: number
  min_intrajornada_minutes_4h_to_6h: number
  min_dsr_hours: number
  legal_source_url?: string | null
  notes?: string | null
  is_active?: boolean
}

export function listWorkRegimes(token: string): Promise<WorkRegime[]> {
  return apiFetch<WorkRegime[]>('/api/v1/work-regimes', { token })
}

export function createWorkRegime(
  token: string,
  payload: WorkRegimePayload,
): Promise<WorkRegime> {
  return apiFetch<WorkRegime>('/api/v1/work-regimes', {
    method: 'POST',
    token,
    body: JSON.stringify(payload),
  })
}

export function updateWorkRegime(
  token: string,
  id: string,
  payload: Partial<WorkRegimePayload>,
): Promise<WorkRegime> {
  return apiFetch<WorkRegime>(`/api/v1/work-regimes/${id}`, {
    method: 'PATCH',
    token,
    body: JSON.stringify(payload),
  })
}
