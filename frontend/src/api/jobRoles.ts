import { apiFetch } from './client'

export interface JobRole {
  id: string
  company_id: string
  name: string
}

export function listJobRoles(token: string): Promise<JobRole[]> {
  return apiFetch<JobRole[]>('/api/v1/job-roles', { token })
}

export function createJobRole(token: string, name: string): Promise<JobRole> {
  return apiFetch<JobRole>('/api/v1/job-roles', {
    method: 'POST',
    token,
    body: JSON.stringify({ name }),
  })
}

export function updateJobRole(token: string, id: string, name: string): Promise<JobRole> {
  return apiFetch<JobRole>(`/api/v1/job-roles/${id}`, {
    method: 'PATCH',
    token,
    body: JSON.stringify({ name }),
  })
}

export function deleteJobRole(token: string, id: string): Promise<void> {
  return apiFetch<void>(`/api/v1/job-roles/${id}`, { method: 'DELETE', token })
}
