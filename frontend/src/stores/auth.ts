import { reactive } from 'vue'

import {
  fetchMe,
  login as loginRequest,
  registerCompany as registerCompanyRequest,
  type AuthResponse,
  type Company,
  type LoginPayload,
  type RegisterCompanyPayload,
  type User,
} from '../api/auth'

const TOKEN_KEY = 'escala.token'

interface AuthState {
  token: string | null
  user: User | null
  company: Company | null
}

const state = reactive<AuthState>({
  token: localStorage.getItem(TOKEN_KEY),
  user: null,
  company: null,
})

function setSession(response: AuthResponse): void {
  state.token = response.access_token
  state.user = response.user
  state.company = response.company ?? null
  localStorage.setItem(TOKEN_KEY, response.access_token)
}

function clearSession(): void {
  state.token = null
  state.user = null
  state.company = null
  localStorage.removeItem(TOKEN_KEY)
}

async function login(payload: LoginPayload): Promise<void> {
  setSession(await loginRequest(payload))
}

async function registerCompany(payload: RegisterCompanyPayload): Promise<void> {
  setSession(await registerCompanyRequest(payload))
}

async function restoreSession(): Promise<void> {
  const token = state.token
  if (!token) {
    return
  }

  try {
    state.user = await fetchMe(token)
  } catch {
    clearSession()
  }
}

export function useAuth() {
  return {
    state,
    login,
    registerCompany,
    restoreSession,
    logout: clearSession,
  }
}
