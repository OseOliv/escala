import { apiFetch } from './client'

export interface Department {
  id: string
  company_id: string
  name: string
}

export function listDepartments(token: string): Promise<Department[]> {
  return apiFetch<Department[]>('/api/v1/departments', { token })
}

export function createDepartment(token: string, name: string): Promise<Department> {
  return apiFetch<Department>('/api/v1/departments', {
    method: 'POST',
    token,
    body: JSON.stringify({ name }),
  })
}

export function updateDepartment(
  token: string,
  id: string,
  name: string,
): Promise<Department> {
  return apiFetch<Department>(`/api/v1/departments/${id}`, {
    method: 'PATCH',
    token,
    body: JSON.stringify({ name }),
  })
}

export function deleteDepartment(token: string, id: string): Promise<void> {
  return apiFetch<void>(`/api/v1/departments/${id}`, { method: 'DELETE', token })
}
