import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from './client'
import {
  createAssignment,
  createSchedule,
  deleteAssignment,
  generateSchedule,
  getSchedule,
  listSchedules,
  publishSchedule,
  updateAssignment,
} from './schedules'

function mockJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

function mockNoContentResponse(): Response {
  return {
    ok: true,
    status: 204,
    json: async () => {
      throw new Error('Resposta 204 não tem corpo')
    },
  } as unknown as Response
}

const schedule = {
  id: 's1',
  company_id: 'c1',
  year: 2026,
  month: 1,
  name: 'Janeiro',
  status: 'DRAFT',
  published_at: null,
  published_by_user_id: null,
  created_at: '2026-01-01T00:00:00+00:00',
  updated_at: '2026-01-01T00:00:00+00:00',
}

const assignment = {
  id: 'a1',
  company_id: 'c1',
  schedule_id: 's1',
  employee_id: 'e1',
  start_at: '2026-01-05T08:00:00+00:00',
  end_at: '2026-01-05T17:00:00+00:00',
  break_minutes: 60,
  is_day_off: false,
  notes: null,
  created_at: '2026-01-01T00:00:00+00:00',
  updated_at: '2026-01-01T00:00:00+00:00',
}

describe('schedules api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lista escalas com filtros de ano e mês', async () => {
    const fetchMock = vi.fn().mockResolvedValue(mockJsonResponse([schedule]))
    vi.stubGlobal('fetch', fetchMock)

    const schedules = await listSchedules('token', { year: 2026, month: 1 })

    expect(schedules[0].id).toBe('s1')
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/schedules?year=2026&month=1',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token' }),
      }),
    )
  })

  it('cria, detalha e publica escala', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockJsonResponse(schedule, 201))
      .mockResolvedValueOnce(mockJsonResponse({ ...schedule, assignments: [], validation: [] }))
      .mockResolvedValueOnce(mockJsonResponse({ ...schedule, status: 'PUBLISHED' }))
    vi.stubGlobal('fetch', fetchMock)

    await createSchedule('token', { year: 2026, month: 1, name: 'Janeiro' })
    await getSchedule('token', 's1')
    await publishSchedule('token', 's1')

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      'http://localhost:8000/api/v1/schedules',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://localhost:8000/api/v1/schedules/s1',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token' }),
      }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      'http://localhost:8000/api/v1/schedules/s1/publish',
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('cria e atualiza turno com force', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockJsonResponse({ assignment, validation: [], forced: false }, 201),
      )
      .mockResolvedValueOnce(
        mockJsonResponse({ assignment, validation: [], forced: true }),
      )
    vi.stubGlobal('fetch', fetchMock)

    await createAssignment('token', 's1', {
      employee_id: 'e1',
      start_at: assignment.start_at,
      end_at: assignment.end_at,
      break_minutes: 60,
    })
    await updateAssignment('token', 's1', 'a1', {
      end_at: assignment.end_at,
      force: true,
    })

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      'http://localhost:8000/api/v1/schedules/s1/assignments',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://localhost:8000/api/v1/schedules/s1/assignments/a1',
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({ end_at: assignment.end_at, force: true }),
      }),
    )
  })

  it('remove turno aceitando 204', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockNoContentResponse()))

    await expect(deleteAssignment('token', 's1', 'a1')).resolves.toBeUndefined()
  })

  it('gera escala automática com templates', async () => {
    const generated = {
      schedule: { ...schedule, assignments: [], validation: [] },
      solver_status: 'OPTIMAL',
      elapsed_ms: 1200.5,
      generated_count: 31,
      day_off_count: 186,
      employee_count: 7,
    }
    const fetchMock = vi.fn().mockResolvedValue(mockJsonResponse(generated))
    vi.stubGlobal('fetch', fetchMock)
    const payload = {
      shift_templates: [
        {
          name: 'Manhã',
          start_time: '08:00',
          end_time: '17:00',
          break_minutes: 60,
          min_headcount: 1,
        },
      ],
      replace_existing: true,
      include_day_offs: true,
      timezone: 'America/Sao_Paulo',
    }

    const result = await generateSchedule('token', 's1', payload)

    expect(result.generated_count).toBe(31)
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/schedules/s1/generate',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    )
  })

  it('expõe violações do guardrail no ApiError 422', async () => {
    const body = {
      message: 'O turno viola regras trabalhistas.',
      is_valid: false,
      violations: [
        {
          code: 'MAX_DAILY_HOURS',
          severity: 'ERROR',
          legal_reference: 'CF/88, Art. 7º, XIII',
          message: 'Limite diário excedido.',
          shift_ids: ['a1'],
          details: { worked_minutes: 600 },
        },
      ],
      employees: [],
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(mockJsonResponse(body, 422)),
    )

    try {
      await createAssignment('token', 's1', {
        employee_id: 'e1',
        start_at: assignment.start_at,
        end_at: assignment.end_at,
      })
      throw new Error('Deveria ter falhado')
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError)
      const apiError = error as ApiError
      expect(apiError.status).toBe(422)
      expect(apiError.message).toBe(body.message)
      expect(apiError.payload).toEqual(body)
    }
  })
})
