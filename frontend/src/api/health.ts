const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export interface HealthResponse {
  status: string
}

export async function fetchHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${API_URL}/health`)
    if (!response.ok) {
      return false
    }

    const data = (await response.json()) as HealthResponse
    return data.status === 'ok'
  } catch {
    return false
  }
}
