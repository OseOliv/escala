import { API_URL, ApiError } from './client'

export interface MySchedulePeriod {
  schedule_id: string
  year: number
  month: number
  name: string | null
  published_at: string | null
}

export interface MyEmployeeProfile {
  employee_name: string
  department_name: string | null
  job_role_name: string | null
  work_regime_name: string | null
}

export interface MyScheduleInfo {
  schedule_id: string
  year: number
  month: number
  name: string | null
  published_at: string | null
}

export interface MyAssignment {
  id: string
  start_at: string
  end_at: string
  break_minutes: number
  is_day_off: boolean
  notes: string | null
}

export interface MyMonthSummary {
  work_shifts_count: number
  day_off_count: number
  total_worked_minutes: number
}

export interface MySchedule {
  employee: MyEmployeeProfile
  schedule: MyScheduleInfo
  assignments: MyAssignment[]
  summary: MyMonthSummary
}

export function listMySchedulePeriods(token: string): Promise<MySchedulePeriod[]> {
  return fetchJson<MySchedulePeriod[]>('/api/v1/my-schedule/periods', token)
}

export function getMySchedule(
  token: string,
  year: number,
  month: number,
): Promise<MySchedule> {
  return fetchJson<MySchedule>(`/api/v1/my-schedule?year=${year}&month=${month}`, token)
}

export async function downloadMyScheduleIcs(
  token: string,
  year: number,
  month: number,
): Promise<Blob> {
  const response = await fetch(
    `${API_URL}/api/v1/my-schedule/export.ics?year=${year}&month=${month}`,
    {
      headers: { Authorization: `Bearer ${token}` },
    },
  )

  if (!response.ok) {
    let message = `Erro ${response.status}`
    try {
      const body = (await response.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') {
        message = body.detail
      }
    } catch {
      // Resposta sem JSON: mantém a mensagem padrão.
    }
    throw new ApiError(response.status, message)
  }

  return response.blob()
}

async function fetchJson<T>(path: string, token: string): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
  })

  if (!response.ok) {
    let message = `Erro ${response.status}`
    let payload: unknown
    try {
      const body = (await response.json()) as { detail?: unknown; message?: unknown }
      payload = body
      if (typeof body.message === 'string') {
        message = body.message
      } else if (typeof body.detail === 'string') {
        message = body.detail
      }
    } catch {
      // Resposta sem JSON: mantém a mensagem padrão.
    }
    throw new ApiError(response.status, message, payload)
  }

  return (await response.json()) as T
}
