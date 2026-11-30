import { apiFetch } from './client'

export interface LegalReference {
  id: string
  title: string
  article: string
  summary: string
  url: string
}

export function listLegalReferences(token: string): Promise<LegalReference[]> {
  return apiFetch<LegalReference[]>('/api/v1/legal-references', { token })
}
