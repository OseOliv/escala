import { apiFetch } from './client'

export type UserRole = 'ADMIN' | 'EMPLOYEE'

export interface User {
  id: string
  company_id: string
  name: string
  email: string
  role: UserRole
  is_active: boolean
}

export interface Company {
  id: string
  name: string
  cnpj: string | null
  default_work_regime: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: User
  company?: Company
}

export interface LoginPayload {
  email: string
  password: string
}

export interface RegisterCompanyPayload {
  company_name: string
  cnpj?: string
  admin_name: string
  admin_email: string
  password: string
}

export function login(payload: LoginPayload): Promise<AuthResponse> {
  return apiFetch<AuthResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function registerCompany(payload: RegisterCompanyPayload): Promise<AuthResponse> {
  return apiFetch<AuthResponse>('/api/v1/auth/register-company', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function fetchMe(token: string): Promise<User> {
  return apiFetch<User>('/api/v1/auth/me', { token })
}
