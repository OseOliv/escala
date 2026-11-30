import { afterEach, describe, expect, it, vi } from 'vitest'

import { fetchMe, login, registerCompany } from './auth'
import { ApiError } from './client'

function mockJsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

describe('auth api', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('envia login e retorna o token', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockJsonResponse({
        access_token: 'token-123',
        token_type: 'bearer',
        user: {
          id: '1',
          company_id: '2',
          name: 'Admin',
          email: 'admin@empresa.com',
          role: 'ADMIN',
          is_active: true,
        },
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    const response = await login({ email: 'admin@empresa.com', password: 'senha-segura' })

    expect(response.access_token).toBe('token-123')
    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/auth/login',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ email: 'admin@empresa.com', password: 'senha-segura' }),
      }),
    )
  })

  it('lança ApiError 401 em credenciais inválidas', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(mockJsonResponse({ detail: 'Invalid credentials' }, 401)),
    )

    await expect(login({ email: 'x@y.com', password: 'errada' })).rejects.toMatchObject({
      status: 401,
    })
  })

  it('cadastra empresa e retorna os dados da empresa', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        mockJsonResponse({
          access_token: 'token-123',
          token_type: 'bearer',
          user: {
            id: '1',
            company_id: '2',
            name: 'Admin',
            email: 'admin@empresa.com',
            role: 'ADMIN',
            is_active: true,
          },
          company: {
            id: '2',
            name: 'Empresa A',
            cnpj: '11222333000181',
            default_work_regime: '5x2',
          },
        }),
      ),
    )

    const response = await registerCompany({
      company_name: 'Empresa A',
      admin_name: 'Admin',
      admin_email: 'admin@empresa.com',
      password: 'senha-segura',
    })

    expect(response.company?.name).toBe('Empresa A')
  })

  it('envia o token no cabeçalho Authorization ao buscar /me', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      mockJsonResponse({
        id: '1',
        company_id: '2',
        name: 'Admin',
        email: 'admin@empresa.com',
        role: 'ADMIN',
        is_active: true,
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await fetchMe('token-abc')

    expect(fetchMock).toHaveBeenCalledWith(
      'http://localhost:8000/api/v1/auth/me',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer token-abc' }),
      }),
    )
  })

  it('propaga o status HTTP do erro', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(mockJsonResponse({ detail: 'Conflict' }, 409)),
    )

    await expect(
      registerCompany({
        company_name: 'Empresa A',
        admin_name: 'Admin',
        admin_email: 'admin@empresa.com',
        password: 'senha-segura',
      }),
    ).rejects.toBeInstanceOf(ApiError)
  })
})
