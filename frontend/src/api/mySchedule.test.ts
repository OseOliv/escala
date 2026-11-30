import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from './client'
import {
  downloadMyScheduleIcs,
  getMySchedule,
  listMySchedulePeriods,
} from './mySchedule'

function mockJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

const period = {
  schedule_id: 's1',
  year: 2026,
  month: 1,
  name: 'Janeiro',
  published_at: '2026-01-01T12:00:00+00:00',
}

const schedule = {
  employee: {
    employee_name: 'Maria Silva',
    department_name: 'Operações',
    job_role_name: 'Atendente',
    work_regime_name: '5x2',
  },
  schedule: period,
  assignments: [],
  summary: {
    work_shifts_count: 0,
    day_off_count: 0,
    total_worked_minutes: 0,
  },
}

describe('my schedule api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lista períodos publicados com o token', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJsonResponse([period]))
    vi.stubGlobal('fetch', fetchMock)

    const periods = await listMySchedulePeriods('token')

    expect(periods[0].schedule_id).toBe('s1')
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/my-schedule/periods',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token' }),
      }),
    )
  })

  it('busca a escala do mês', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJsonResponse(schedule))
    vi.stubGlobal('fetch', fetchMock)

    const result = await getMySchedule('token', 2026, 1)

    expect(result.employee.employee_name).toBe('Maria Silva')
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/my-schedule?year=2026&month=1',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token' }),
      }),
    )
  })

  it('baixa o .ics via fetch autenticado sem token na URL', async () => {
    const blob = new Blob(['BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n'], {
      type: 'text/calendar',
    })
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      blob: async () => blob,
    } as Response)
    vi.stubGlobal('fetch', fetchMock)

    const result = await downloadMyScheduleIcs('token-secreto', 2026, 1)

    expect(result).toBe(blob)
    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe(
      'http://localhost:8000/api/v1/my-schedule/export.ics?year=2026&month=1',
    )
    expect(url).not.toContain('token')
    expect(options.headers).toEqual({ Authorization: 'Bearer token-secreto' })
  })

  it('expõe o 404 de perfil não vinculado', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        mockJsonResponse({ detail: 'Employee profile not linked to this user' }, 404),
      ),
    )

    try {
      await listMySchedulePeriods('token')
      throw new Error('Deveria ter falhado')
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError)
      expect((error as ApiError).status).toBe(404)
      expect((error as ApiError).message).toBe(
        'Employee profile not linked to this user',
      )
    }
  })
})
