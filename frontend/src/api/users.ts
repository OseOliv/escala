import type { User, UserRole } from './auth'
import { apiFetch } from './client'

export interface CreateUserPayload {
  name: string
  email: string
  password: string
  role: UserRole
}

export function listUsers(token: string): Promise<User[]> {
  return apiFetch<User[]>('/api/v1/users', { token })
}

export function createUser(token: string, payload: CreateUserPayload): Promise<User> {
  return apiFetch<User>('/api/v1/users', {
    method: 'POST',
    token,
    body: JSON.stringify(payload),
  })
}
