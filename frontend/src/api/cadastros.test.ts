import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  createDepartment,
  deleteDepartment,
  listDepartments,
  updateDepartment,
} from './departments'
import { createEmployee, listEmployees, updateEmployee } from './employees'
import { createJobRole, deleteJobRole } from './jobRoles'
import { listLegalReferences } from './legalReferences'
import { createWorkRegime, updateWorkRegime } from './workRegimes'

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

describe('cadastros api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lista departamentos com o token', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(mockJsonResponse([{ id: 'd1', company_id: 'c1', name: 'Operações' }]))
    vi.stubGlobal('fetch', fetchMock)

    const departments = await listDepartments('token-abc')

    expect(departments[0].name).toBe('Operações')
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/departments',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token-abc' }),
      }),
    )
  })

  it('cria e atualiza departamento', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockJsonResponse({ id: 'd1', company_id: 'c1', name: 'RH' }, 201))
      .mockResolvedValueOnce(
        mockJsonResponse({ id: 'd1', company_id: 'c1', name: 'Pessoas' }),
      )
    vi.stubGlobal('fetch', fetchMock)

    await createDepartment('token', 'RH')
    await updateDepartment('token', 'd1', 'Pessoas')

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      'http://localhost:8000/api/v1/departments',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ name: 'RH' }) }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://localhost:8000/api/v1/departments/d1',
      expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ name: 'Pessoas' }) }),
    )
  })

  it('resolve delete 204 sem tentar ler JSON', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(mockNoContentResponse()))

    await expect(deleteDepartment('token', 'd1')).resolves.toBeUndefined()
  })

  it('cria e remove cargo', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        mockJsonResponse({ id: 'j1', company_id: 'c1', name: 'Atendente' }, 201),
      )
      .mockResolvedValueOnce(mockNoContentResponse())
    vi.stubGlobal('fetch', fetchMock)

    await createJobRole('token', 'Atendente')
    await deleteJobRole('token', 'j1')

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      'http://localhost:8000/api/v1/job-roles',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://localhost:8000/api/v1/job-roles/j1',
      expect.objectContaining({ method: 'DELETE' }),
    )
  })

  it('cria e atualiza regime de trabalho', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockJsonResponse({ id: 'r1', name: '4x3' }, 201))
      .mockResolvedValueOnce(mockJsonResponse({ id: 'r1', name: '4x3', is_active: false }))
    vi.stubGlobal('fetch', fetchMock)

    await createWorkRegime('token', {
      name: '4x3',
      work_days: 4,
      off_days: 3,
      max_daily_hours: '8.00',
      max_weekly_hours: '32.00',
      min_intershift_hours: 11,
      min_intrajornada_minutes_over_6h: 60,
      min_intrajornada_minutes_4h_to_6h: 15,
      min_dsr_hours: 24,
    })
    await updateWorkRegime('token', 'r1', { is_active: false })

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      'http://localhost:8000/api/v1/work-regimes',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://localhost:8000/api/v1/work-regimes/r1',
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({ is_active: false }),
      }),
    )
  })

  it('lista e cria colaborador sem enviar CPF completo na resposta', async () => {
    const employee = {
      id: 'e1',
      company_id: 'c1',
      user_id: null,
      name: 'Maria',
      registration_code: null,
      cpf_masked: '***.***.***-25',
      contract_type: 'CLT',
      department_id: null,
      job_role_id: null,
      work_regime_id: null,
      restrictions: { preferred_shift: null, unavailable_weekdays: [], notes: null },
      is_active: true,
    }
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(mockJsonResponse([employee]))
      .mockResolvedValueOnce(mockJsonResponse(employee, 201))
    vi.stubGlobal('fetch', fetchMock)

    const employees = await listEmployees('token')
    const created = await createEmployee('token', {
      name: 'Maria',
      cpf: '52998224725',
      contract_type: 'CLT',
    })

    expect(employees[0].cpf_masked).toBe('***.***.***-25')
    expect(created.cpf_masked).toBe('***.***.***-25')
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      'http://localhost:8000/api/v1/employees',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ name: 'Maria', cpf: '52998224725', contract_type: 'CLT' }),
      }),
    )
  })

  it('atualiza colaborador', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(mockJsonResponse({ id: 'e1', name: 'Maria Souza', is_active: false }))
    vi.stubGlobal('fetch', fetchMock)

    await updateEmployee('token', 'e1', { name: 'Maria Souza', is_active: false })

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/employees/e1',
      expect.objectContaining({
        method: 'PATCH',
        body: JSON.stringify({ name: 'Maria Souza', is_active: false }),
      }),
    )
  })

  it('lista fontes legais oficiais', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        mockJsonResponse([
          {
            id: 'clt-art-66',
            title: 'Interjornada',
            article: 'CLT, Art. 66',
            summary: 'Onze horas entre jornadas.',
            url: 'https://www.planalto.gov.br/ccivil_03/decreto-lei/del5452.htm',
          },
        ]),
      ),
    )

    const references = await listLegalReferences('token')

    expect(references).toHaveLength(1)
    expect(references[0].article).toBe('CLT, Art. 66')
  })
})
