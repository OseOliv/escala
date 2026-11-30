import { apiFetch } from './client'

export type ScheduleStatus = 'DRAFT' | 'PUBLISHED'

export interface Schedule {
  id: string
  company_id: string
  year: number
  month: number
  name: string | null
  status: ScheduleStatus
  published_at: string | null
  published_by_user_id: string | null
  created_at: string
  updated_at: string
}

export interface ShiftAssignment {
  id: string
  company_id: string
  schedule_id: string
  employee_id: string
  start_at: string
  end_at: string
  break_minutes: number
  is_day_off: boolean
  notes: string | null
  created_at: string
  updated_at: string
}

export interface RuleViolation {
  code: string
  severity: 'ERROR' | 'WARNING'
  legal_reference: string
  message: string
  shift_ids: string[]
  details: Record<string, unknown>
  employee_id?: string
  employee_name?: string
}

export interface EmployeeValidation {
  employee_id: string
  employee_name: string
  is_valid: boolean
  violations: RuleViolation[]
}

export interface ScheduleDetail extends Schedule {
  assignments: ShiftAssignment[]
  validation: EmployeeValidation[]
}

export interface SchedulePayload {
  year: number
  month: number
  name?: string | null
}

export interface AssignmentPayload {
  employee_id: string
  start_at: string
  end_at: string
  break_minutes?: number
  is_day_off?: boolean
  notes?: string | null
  force?: boolean
}

export interface AssignmentMutationResponse {
  assignment: ShiftAssignment
  validation: EmployeeValidation[]
  forced: boolean
}

export interface ScheduleValidationError {
  message: string
  is_valid: false
  violations: RuleViolation[]
  employees: EmployeeValidation[]
}

export interface ShiftTemplate {
  name: string
  start_time: string
  end_time: string
  break_minutes: number
  min_headcount: number
}

export interface GenerateSchedulePayload {
  shift_templates: ShiftTemplate[]
  employee_ids?: string[] | null
  replace_existing?: boolean
  include_day_offs?: boolean
  timezone?: string
}

export interface GenerateScheduleResponse {
  schedule: ScheduleDetail
  solver_status: string
  elapsed_ms: number
  generated_count: number
  day_off_count: number
  employee_count: number
}

export interface ScheduleFilters {
  year?: number
  month?: number
}

function buildQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      search.set(key, String(value))
    }
  }
  const query = search.toString()
  return query ? `?${query}` : ''
}

export function listSchedules(token: string, filters: ScheduleFilters = {}): Promise<Schedule[]> {
  return apiFetch<Schedule[]>(
    `/api/v1/schedules${buildQuery({ year: filters.year, month: filters.month })}`,
    { token },
  )
}

export function createSchedule(token: string, payload: SchedulePayload): Promise<Schedule> {
  return apiFetch<Schedule>('/api/v1/schedules', {
    method: 'POST',
    token,
    body: JSON.stringify(payload),
  })
}

export function getSchedule(token: string, id: string): Promise<ScheduleDetail> {
  return apiFetch<ScheduleDetail>(`/api/v1/schedules/${id}`, { token })
}

export function publishSchedule(token: string, id: string): Promise<Schedule> {
  return apiFetch<Schedule>(`/api/v1/schedules/${id}/publish`, {
    method: 'POST',
    token,
  })
}

export function generateSchedule(
  token: string,
  scheduleId: string,
  payload: GenerateSchedulePayload,
): Promise<GenerateScheduleResponse> {
  return apiFetch<GenerateScheduleResponse>(
    `/api/v1/schedules/${scheduleId}/generate`,
    {
      method: 'POST',
      token,
      body: JSON.stringify(payload),
    },
  )
}

export function createAssignment(
  token: string,
  scheduleId: string,
  payload: AssignmentPayload,
): Promise<AssignmentMutationResponse> {
  return apiFetch<AssignmentMutationResponse>(`/api/v1/schedules/${scheduleId}/assignments`, {
    method: 'POST',
    token,
    body: JSON.stringify(payload),
  })
}

export function updateAssignment(
  token: string,
  scheduleId: string,
  assignmentId: string,
  payload: Partial<AssignmentPayload>,
): Promise<AssignmentMutationResponse> {
  return apiFetch<AssignmentMutationResponse>(
    `/api/v1/schedules/${scheduleId}/assignments/${assignmentId}`,
    {
      method: 'PATCH',
      token,
      body: JSON.stringify(payload),
    },
  )
}

export function deleteAssignment(
  token: string,
  scheduleId: string,
  assignmentId: string,
): Promise<void> {
  return apiFetch<void>(`/api/v1/schedules/${scheduleId}/assignments/${assignmentId}`, {
    method: 'DELETE',
    token,
  })
}
