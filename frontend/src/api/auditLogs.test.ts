import { afterEach, describe, expect, it, vi } from 'vitest'

import { listAuditLogs } from './auditLogs'

function mockJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

describe('audit logs api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('lista logs com filtros e limite', async () => {
    const log = {
      id: 'l1',
      company_id: 'c1',
      actor_user_id: 'u1',
      entity_type: 'shift_assignment',
      entity_id: 'a1',
      action: 'CREATE',
      before_data: null,
      after_data: { employee_id: 'e1' },
      created_at: '2026-01-01T00:00:00+00:00',
    }
    const fetchMock = vi.fn().mockResolvedValue(mockJsonResponse([log]))
    vi.stubGlobal('fetch', fetchMock)

    const logs = await listAuditLogs('token', {
      entity_type: 'shift_assignment',
      entity_id: 'a1',
      limit: 25,
    })

    expect(logs[0].action).toBe('CREATE')
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/audit-logs?entity_type=shift_assignment&entity_id=a1&limit=25',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token' }),
      }),
    )
  })
})
