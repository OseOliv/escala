export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'
const REQUEST_TIMEOUT_MS = 10_000

export class ApiError extends Error {
  readonly status: number
  readonly payload: unknown

  constructor(status: number, message: string, payload?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.payload = payload
  }
}

interface RequestOptions extends RequestInit {
  token?: string
}

export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { token, headers, ...rest } = options
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)

  try {
    const response = await fetch(`${API_URL}${path}`, {
      ...rest,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(headers as Record<string, string> | undefined),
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

    if (response.status === 204) {
      return undefined as T
    }

    return (await response.json()) as T
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(0, 'Tempo de resposta esgotado. Tente novamente.')
    }
    throw error
  } finally {
    clearTimeout(timeoutId)
  }
}
