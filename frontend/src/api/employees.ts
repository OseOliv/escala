import { apiFetch } from './client'

export type ContractType = 'CLT' | 'INTERN' | 'APPRENTICE' | 'OTHER'

export interface EmployeeRestrictions {
  preferred_shift: string | null
  unavailable_weekdays: number[]
  notes: string | null
}

export interface Employee {
  id: string
  company_id: string
  user_id: string | null
  name: string
  registration_code: string | null
  cpf_masked: string | null
  contract_type: ContractType
  department_id: string | null
  job_role_id: string | null
  work_regime_id: string | null
  restrictions: EmployeeRestrictions
  is_active: boolean
}

export interface EmployeePayload {
  name: string
  registration_code?: string | null
  cpf?: string | null
  contract_type: ContractType
  department_id?: string | null
  job_role_id?: string | null
  work_regime_id?: string | null
  restrictions?: EmployeeRestrictions
  is_active?: boolean
}

export function listEmployees(token: string): Promise<Employee[]> {
  return apiFetch<Employee[]>('/api/v1/employees', { token })
}

export function createEmployee(token: string, payload: EmployeePayload): Promise<Employee> {
  return apiFetch<Employee>('/api/v1/employees', {
    method: 'POST',
    token,
    body: JSON.stringify(payload),
  })
}

export function updateEmployee(
  token: string,
  id: string,
  payload: Partial<EmployeePayload>,
): Promise<Employee> {
  return apiFetch<Employee>(`/api/v1/employees/${id}`, {
    method: 'PATCH',
    token,
    body: JSON.stringify(payload),
  })
}

export function deleteEmployee(token: string, id: string): Promise<void> {
  return apiFetch<void>(`/api/v1/employees/${id}`, { method: 'DELETE', token })
}
